#=============================================================================#
# Author:     Hanöfner Harald (C) Copyright 2016-2019
# License:    MIT License
#=============================================================================#

"""
Implement the printing service.
"""

import re
import os
import atexit
import tempfile
import subprocess
import codecs

import wx

import aclib.ui.console

from tmorganizer import conf
from tmorganizer.core import units
from tmorganizer.utils import basic
from tmorganizer.ui.dialogs import printdlg


# Some definitions
XMLNS = r"http://4hy.de/tmorganizer/printing"
XMLHEAD = """
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<!-- *********************************************************************** -->
<!-- XML template for printing-->
<!-- *********************************************************************** -->
"""

# Map definition for clearing color attributes in xsl data
XSL_SEARCHER = {
    "enc": re.compile(
        b'<\? *xml.+?encoding *= *"(?P<enc>.+?)".*\?>', re.I | re.S),  # search in bytes!
    "sep": re.compile(
        ' *[\r\n]+ *', re.I | re.S),
    "tag": re.compile(
        '<xsl:attribute.+?</xsl:attribute>|<fo:.+?>', re.I | re.S),
    "color": re.compile(
        '[a-z-]*color *= *".+?" *', re.I | re.S),
    "color_attr": re.compile(
        'name *= *"[a-z-]*color"', re.I | re.S),
    "border": re.compile(
        'border(-bottom|-left|-right|-top)? *= *".+?" *', re.I | re.S),
    "border_attr": re.compile(
        'name *= *"border(-bottom|-left|-right|-top)?"', re.I | re.S),
}

#=============================================================================#

# Cache for created temporary files or dirs which should be removed at exit
_temporary_paths = []


def _remove_temp():
    """Delete temporary files or dirs"""
    for tempf in _temporary_paths:
        basic.remove_path(tempf)


atexit.register(_remove_temp)

#=============================================================================#


def clear_colors(xsldata):
    """Clears all fg-, bg- and border-colors from given xsldata"""
    def _sub(matchobj):
        value = matchobj.group()
        if value.lower().startswith("<xsl:attribute"):
            onelinevalue = XSL_SEARCHER["sep"].sub("", value)
            if XSL_SEARCHER["color_attr"].search(onelinevalue):
                value = "<!-- {} -->".format(value)
            elif XSL_SEARCHER["border_attr"].search(onelinevalue):
                value += ('<xsl:attribute name="border-color">'
                          'black</xsl:attribute>')
        else:
            value = XSL_SEARCHER["color"].sub("", value)
            value = XSL_SEARCHER["border"].sub('\g<0> border-color="black" ',
                                               value, 1)
        return value
    return XSL_SEARCHER["tag"].sub(_sub, xsldata)


def find_xml_encoding(fname):
    """Detect the encoding of the given xml file"""
    with open(fname, "rb") as f:
        if f.read(3) == codecs.BOM_UTF8:
            return "utf-8"
        f.seek(0)
        match = XSL_SEARCHER["enc"].search(f.read(2048))  # must be enough
        if match:
            return match.group("enc").decode()
    return None  # use platform dependent encoding

#=============================================================================#


class XMLBase:
    def __init__(self, xmldata=[], indent=2):
        self.data = xmldata
        self.indent = indent
        self.level = 0

    def __conv_attr_dict2str(self, attr):
        if not attr:
            return ""
        sl = []
        for a, value in sorted(attr.items()):
            sl.append('{}="{}"'.format(a, basic.escape_html(value)))
        return " " + " ".join(sl)

    #==========#

    def add(self, tag, text=None, attr={}):
        # Build xml line
        if text is None and not attr:
            if tag:
                line = "<{}>".format(tag)
            else:
                line = ""  # an empty line
        elif text is None:
            sattr = self.__conv_attr_dict2str(attr)
            line = "<{}{}>".format(tag, sattr)
        else:
            sattr = self.__conv_attr_dict2str(attr)
            etext = basic.escape_html(text)
            line = "<{}{}>{}</{}>".format(tag, sattr, etext, tag)

        # Reduce level
        closing_tag = tag.startswith("/")
        if closing_tag:
            self.level -= 1

        # Add to data buffer
        self.data.append("{}{}\n".format(
            (self.level * self.indent) * " ", line))

        # Extend level
        if tag and not closing_tag and text is None:
            self.level += 1

    def reset_level(self):
        self.level = 0

    def get_data(self):
        return self.data


#=============================================================================#

class PrintError(Exception):
    pass


class PrintBase:
    def __init__(self, parent, title, data):
        self.parent = parent
        self.title = title
        self.data = data  # a list of data objects

        # Set this as pre default; can be changed in temp choice dlg
        self.save_pdf2path = conf.opt["print/openSaveDlg"]
        self.ign_fgbgcolors = conf.opt["print/ignColors"]

    #==========#

    def _err_message(self, err):
        msgdlg = wx.MessageDialog(self.parent, str(err),
                                  _("Print error"), wx.OK | wx.ICON_ERROR)
        msgdlg.ShowModal()

    def _print_xsl2pdf(self, templatepath, template_name, xmltext):
        # Print/save xml
        if not templatepath:
            fdlg = wx.FileDialog(self.parent, _("Save XML-file"),
                                 "", template_name,
                                 wildcard="XML file (*.xml)|*.xml",
                                 style=wx.FD_SAVE)
            if fdlg.ShowModal() != wx.ID_OK:
                return

            xmlpath = fdlg.GetPath()
            with open(xmlpath, "w", encoding="utf-8") as f:
                f.write(xmltext)
            return

        # Clear colors when ignore option is set
        if self.ign_fgbgcolors:
            # Read and convert
            encoding = find_xml_encoding(templatepath)
            with open(templatepath, "r", encoding=encoding) as f:
                xsldata = clear_colors(f.read())
            # Write
            templatepath = "{}_no_colors.tmp".format(templatepath)
            with open(templatepath, "w", encoding=encoding) as f:
                f.write(xsldata)
            _temporary_paths.append(templatepath)

        # Detect the converter
        for searchpath in [conf.CONFIGDIR_USER, conf.CONFIGDIR]:
            converter = basic.get_abs_dir(conf.opt["print/convCmd"],
                                          cwd=searchpath)
            if os.path.exists(converter):
                break
        else:
            raise PrintError("Converter '{}' does not exist!".format(
                conf.opt["print/convCmd"]))

        # Clean output path buffer
        for templ in list(conf.opt["print/outputPaths"].keys()):
            if not os.path.exists(templ):
                conf.opt["print/outputPaths"].pop(templ, None)

        # Create a tempdir
        tempdir = tempfile.mkdtemp()
        _temporary_paths.append(tempdir)

        # Detect the pdf output path
        pdfpath = conf.opt["print/outputPaths"].get(templatepath.lower())
        if not pdfpath:
            if self.save_pdf2path:
                pdfpath = os.path.join(os.path.expanduser("~"), template_name)
            else:
                pdfpath = os.path.join(tempdir, template_name)
            pdfpath += ".pdf"

        if self.save_pdf2path:
            fdlg = wx.FileDialog(self.parent, _("Save PDF-file"),
                                 *os.path.split(pdfpath),
                                 wildcard=basic.get_fd_wildcards(5),
                                 style=wx.FD_SAVE)
            if fdlg.ShowModal() != wx.ID_OK:
                return
            pdfpath = fdlg.GetPath()

        pdfdir = os.path.dirname(pdfpath)
        if not os.path.exists(pdfdir):
            raise PrintError("Pdf output dir '{}' does not exist!".format(
                pdfdir))
        elif os.path.exists(pdfpath):
            basic.remove_path(pdfpath, silent=False)

        # Write xml file
        xmlpath = os.path.join(tempdir, template_name + ".xml")
        with open(xmlpath, "w", encoding="utf-8") as f:
            f.write(xmltext)

        # Open process with args:
        # CONVERTER, XMLFILE, XSLFILE, PDFFILE, LANG
        printlang = conf.opt["print/language"]
        args = [converter, xmlpath, templatepath, pdfpath, printlang]

        # Pipe output in text control
        if conf.opt["print/showStatus"]:
            p = subprocess.Popen(args, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, shell=True,
                                 universal_newlines=True,
                                 creationflags=subprocess.CREATE_NEW_CONSOLE)

            dlg = printdlg.ConsoleDialog(self.parent, _("Printing status..."))
            dlg.console.AcceptMouseInput(False)
            if conf.opt["print/autoCloseStatus"]:
                dlg.FitWindow2Text(max(map(len, args)) + 13)
            dlg.Show()
            dlg.Update()
            self.parent.Update()

            textout = aclib.ui.console.RedirectTextOut(dlg.console)

            def echo(s): return textout.write(s+"\n")

            # Print header
            echo("="*41)
            echo("Call converter with following options ...")
            echo("="*41)
            echo("")
            echo("Converter: '{}'".format(converter))
            echo("Template : '{}'".format(templatepath))
            echo("Xml file : '{}'".format(xmlpath))
            echo("Pdf file : '{}'".format(pdfpath))
            echo("Language : '{}'".format(printlang))
            echo("")
            echo("="*17)
            echo("Run converter ...")
            echo("="*17)
            echo("")

            # Print status messages
            while True:
                line = p.stdout.readline()
                if not line:
                    break
                echo(line.rstrip())
                wx.GetApp().Yield(onlyIfNeeded=False)

            dlg.console.AcceptMouseInput(True)
            if conf.opt["print/autoCloseStatus"]:
                def _close():
                    try:
                        if not dlg:
                            return
                        elif self.parent.FindFocus() != dlg.console:
                            dlg.OnClose(None)
                        else:
                            wx.CallLater(500, _close)
                    except Exception:
                        pass
                wx.CallLater(500, _close)
        else:
            p = subprocess.Popen(args)


class PrintTemplate(PrintBase):
    def __init__(self, parent, title, data):
        """
        Prints a standard template.
        parent = a widget object that works as a parent
        title = the title of the template
        data = a [unsorted] list of node objects
        """
        super().__init__(parent, title, data)

    def _get_xmltext(self, template_head, selprio=0, atypes=set()):
        # Separate between whole topnodes and selected nodes
        topnodes = set()  # meeting nodes
        selnodes = set()  # selected nodes
        for node in self.data:
            selnodes.add(node)
            if isinstance(node, units.MNode):
                topnodes.add(node)
            else:
                topnodes.add(node.get_top())

        # Collect containing students
        students = set()
        for topnode in topnodes:
            students.add(topnode.get_student())
            students.update(topnode.get_assistant_students())
            for subnode in topnode.iter_all():
                students.add(subnode.get_student())
                students.update(subnode.get_assistant_students())
        students.discard(units.Student())  # remove empty student if exist!

        # Xml adder
        xml = XMLBase([template_head.lstrip()])

        # Build xml tree
        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns": XMLNS})

        # Add project elements
        xml.add(r"project")
        attr = conf.p.get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        # Add student elements
        xml.add(r"students")
        for student in sorted(students):
            xml.add(r"student")
            attr = student.get_unique_attr()
            for key, value in attr:
                xml.add(key, value)
            xml.add(r"/student")
        xml.add(r"/students")

        # Add meeting and its subnode elements
        def walk_node(node, level=0):
            objtyp = node.get_objtype_str()
            attr = node.get_unique_attr()

            # Check if selected and in assignment types
            selected = int((selprio == 0 or node in selnodes) and
                           (not atypes or node.typ in atypes))

            xml.add(r"node", attr={"selected": str(selected), "typ": objtyp})
            for key, value in attr:
                if isinstance(value, list):
                    # Create subelements if a list of tuples is given
                    xml.add(key)
                    for subkey, subvalue in value:
                        xml.add(subkey, subvalue)
                    xml.add(r"/{}".format(key))
                else:
                    # Create the element
                    xml.add(key, value)

            if node.children:
                for child in node.children:
                    walk_node(child, level+1)

            xml.add(r"/node")

        xml.add(r"meetings")
        for topnode in sorted(topnodes):
            walk_node(topnode)
        xml.add(r"/meetings")

        xml.add(r"/tmodata")

        return "".join(xml.get_data())

    #==========#

    def print_it(self, template="", whole_weeks=False, xml_output=False):
        usertempdir = basic.get_abs_dir(conf.opt["print/userTempDir"],
                                        cwd=conf.CONFIGDIR_USER)
        selprio = 0
        atypes = set()

        # Check existing of printing template
        if not self.data or whole_weeks:
            dlg = printdlg.ChoiceDatesDialog(self.parent, self.data)
            if dlg.ShowModal() != wx.ID_OK:
                return

            mindt, maxdt = dlg.GetMinMaxDate()
            dlg.Destroy()

            # Get time bounded data
            self.data = conf.p.meetings.get_nodes2period(mindt, maxdt)
            if not self.data:
                self._err_message(_("No printing data found!"))
                return

        # Get the current template filename or an empty sting, if xml is on
        if xml_output:
            template = ""
            templatepath = None
        elif not template:
            # Collect templates; list like [(path, name, isstd), ..]
            templates = []
            for templ, name in conf.STD_TEMPLATES:
                path = os.path.join(conf.TEMPLDIR, templ)
                templates.append((path, name, True))
            for templ in basic.get_files2dir(usertempdir, 1, r".*\.(xsl)$"):
                path = os.path.join(usertempdir, templ)
                templates.append((path, os.path.splitext(templ)[0], False))

            # Open choice dialog
            dlg = printdlg.ChoiceTemplateDialog(self.parent,
                                                _("Choose printing template"),
                                                templates)
            if dlg.ShowModal() != wx.ID_OK:
                return

            self.save_pdf2path = dlg.IsSavePdf2Path()  # update mode
            self.ign_fgbgcolors = dlg.IsIgnoreFgBgColors()  # update mode

            template = dlg.GetTemplatePath()
            selprio = dlg.GetSelectionPrio()
            atypes = set(dlg.GetATypes())
            dlg.Destroy()

        # Check the template path
        if template:
            templatepath = os.path.join(usertempdir, template)
            if not os.path.isfile(templatepath):
                self._err_message(_("Printing template doesn't exist!"))
                return

        # Detect name (standard name or basename of path)
        snames = dict((t.lower(), n) for t, n in conf.STD_TEMPLATES)
        base = os.path.basename(template)
        templatename = os.path.splitext(snames.get(base.lower(), base))[0]

        # Print template
        try:
            # Form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD, selprio, atypes)
            # Do print
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        except Exception as err:
            self._err_message(err)


class PrintStudents(PrintBase):
    def __init__(self, parent, title, data):
        """
        Prints a student template.
        parent = a widget object that works as a parent
        title = the title of the template
        data = a list of students
        """
        super().__init__(parent, title, data)

        # Overwrite default values
        self.save_pdf2path = False

    def _get_xmltext(self, template_head):
        # Xml adder
        xml = XMLBase([template_head.lstrip()])

        # Build xml tree
        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns": XMLNS})

        # Add project elements
        xml.add(r"project")
        attr = conf.p.get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        # Add student elements
        xml.add(r"students")
        for student in sorted(conf.p.students):
            selected = str(int(student in self.data))
            xml.add(r"student", attr={"selected": selected})

            attr = student.get_unique_attr()
            for key, value in attr:
                xml.add(key, value)
            xml.add(r"/student")
        xml.add(r"/students")

        xml.add(r"/tmodata")
        return "".join(xml.get_data())

    #==========#

    def print_it(self, template=r"stu-list.xsl"):
        templatepath = os.path.join(conf.TEMPLDIR, template)
        templatename = _("Students")
        try:
            # Form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD)
            # Do print
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        except Exception as err:
            self._err_message(err)
