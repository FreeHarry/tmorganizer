# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        printing.py
Author:      Hanöfner Harald
Created:     14.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Implement the printing service.

"""

import wx
from wx.adv import BitmapComboBox, DatePickerCtrl
import sys
import re
import os
import atexit
import tempfile
import shutil
import subprocess
import codecs
from collections import OrderedDict

import hhConsole

import tmoglob
import tmodata
import tmoimg
import baselist
import checkdlg

# some definitions
XMLNS = r"http://4hy.de/tmorganizer/printing"
XMLHEAD = """
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<!-- *********************************************************************** -->
<!-- XML template for printing-->
<!-- *********************************************************************** -->
"""

#=============================================================================#

# function to delete last tempfiles created inside class PrintTemplate
_tempfiles2remove = []
def _remove_temp():
    for tempf in _tempfiles2remove:
        tmoglob.remove_path(tempf)

atexit.register(_remove_temp)

# function to clear color in xsl data
xsl_searcher = {
    "enc": re.compile(
        b'<\? *xml.+?encoding *= *"(?P<enc>.+?)".*\?>', re.I|re.S),  # search in bytes!
    "sep": re.compile(
        ' *[\r\n]+ *', re.I|re.S),
    "tag": re.compile(
        '<xsl:attribute.+?</xsl:attribute>|<fo:.+?>', re.I|re.S),
    "color": re.compile(
        '[a-z-]*color *= *".+?" *', re.I|re.S),
    "color_attr": re.compile(
        'name *= *"[a-z-]*color"', re.I|re.S),
    "border": re.compile(
        'border(-bottom|-left|-right|-top)? *= *".+?" *', re.I|re.S),
    "border_attr": re.compile(
        'name *= *"border(-bottom|-left|-right|-top)?"', re.I|re.S),
    }

def clear_colors(xsldata):
    """Clears all fg-, bg- and border-colors from given xsldata"""
    def _sub(matchobj):
        value = matchobj.group()
        if value.lower().startswith("<xsl:attribute"):
            onelinevalue = xsl_searcher["sep"].sub("", value)
            if xsl_searcher["color_attr"].search(onelinevalue):
                value = "<!-- %s -->" % value
            elif xsl_searcher["border_attr"].search(onelinevalue):
                value += ('<xsl:attribute name="border-color">'
                    'black</xsl:attribute>')
        else:
            value = xsl_searcher["color"].sub("", value)
            value = xsl_searcher["border"].sub('\g<0> border-color="black" ',
                value, 1)
        return value
    return xsl_searcher["tag"].sub(_sub, xsldata)

# function to find the encoding of xml file
def find_xml_encoding(fname):
    with open(fname, "rb") as f:
        if f.read(3) == codecs.BOM_UTF8:
            return "utf-8"
        f.seek(0)
        match = xsl_searcher["enc"].search(f.read(2048))  # must be enough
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
            sl.append('{}="{}"'.format(a, tmoglob.escape_html(value)))
        return " "  + " ".join(sl)

    #=========================================================================#

    def add(self, tag, text=None, attr={}):
        # build xml line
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
            etext = tmoglob.escape_html(text)
            line = "<{}{}>{}</{}>".format(tag, sattr, etext, tag)

        # reduce level
        closing_tag = tag.startswith("/")
        if closing_tag:
            self.level -= 1

        # add to data buffer
        self.data.append("{}{}\n".format((self.level * self.indent) * " ", line))

        # extend level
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

        # set this as pre default; can be changed in temp choice dlg
        self.save_pdf2path = tmoglob.opt["save_pdf2path"]
        self.ign_fgbgcolors = tmoglob.opt["ign_bg_fg_colors"]

    #=========================================================================#

    def _err_message(self, err):
        msgdlg = wx.MessageDialog(self.parent,
            _("Print error:") + " %s" % err,
            _("Printing"), wx.OK|wx.ICON_ERROR)
        msgdlg.ShowModal()

    def _print_xsl2pdf(self, templatepath, template_name, xmltext):
        # print/save xml
        if not templatepath:
            fdlg = wx.FileDialog(self.parent, _("Save XML-file"),
                "", template_name,
                wildcard="XML file (*.xml)|*.xml",
                style=wx.FD_SAVE)
            if fdlg.ShowModal() != wx.ID_OK:
                return

            xmlpath = os.path.splitext(fdlg.GetPath())[0] + ".xml"
            with open(xmlpath, "w", encoding="utf-8") as f:
                f.write(xmltext)
            return

        # clear colors when ignore option is set
        if self.ign_fgbgcolors:
            # read and convert
            encoding = find_xml_encoding(templatepath)
            with open(templatepath, "r", encoding=encoding) as f:
                xsldata = clear_colors(f.read())
            # write
            templatepath = "%s_no_colors.tmp" % templatepath
            with open(templatepath, "w", encoding=encoding) as f:
                f.write(xsldata)
            _tempfiles2remove.append(templatepath)

        converter = tmoglob.get_abs_dir(tmoglob.opt["converter_cmd"])
        xmlpath = None
        if self.save_pdf2path:
            fdlg = wx.FileDialog(self.parent, _("Save PDF-file"),
                "", template_name,
                wildcard="PDF file (*.pdf)|*.pdf",
                style=wx.FD_SAVE)
            if fdlg.ShowModal() != wx.ID_OK:
                return
            xmlpath = os.path.splitext(fdlg.GetPath())[0]
            with open(xmlpath, "w", encoding="utf-8") as f:
                f.write(xmltext)
            _tempfiles2remove.append(xmlpath)
        else:
            tempdir = tempfile.mkdtemp()
            xmlpath = os.path.join(tempdir, template_name)
            with open(xmlpath, "w", encoding="utf-8") as f:
                f.write(xmltext)
            _tempfiles2remove.append(tempdir)

        if not xmlpath:
            return

        # register files to remove
        pdfpath = xmlpath + ".pdf"
        if os.path.exists(pdfpath):
            tmoglob.remove_path(pdfpath)
        if not self.save_pdf2path:
            _tempfiles2remove.append(pdfpath)

        # open process with args:
        # CONVERTER, XMLFILE, XSLFILE, PDFFILE, LANG
        args = [converter, xmlpath, templatepath, pdfpath, tmoglob.lang_pt]

        # pipe output in text control
        if tmoglob.opt["show_print_status"]:
            p = subprocess.Popen(args, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, shell=True, universal_newlines=True,
                creationflags=subprocess.CREATE_NEW_CONSOLE)

            dlg = ConsoleDlg(self.parent, _("Printing status..."))
            dlg.console.AcceptMouseInput(False)
            if tmoglob.opt["auto_close_print_status"]:
                dlg.FitWindow2Text(max(map(len, args)) + 13)
            dlg.Show()
            dlg.Update()
            self.parent.Update()

            textout = hhConsole.RedirectTextOut(dlg.console)
            echo = lambda s: textout.write(s+"\n")

            # print header
            echo("="*41)
            echo("Call converter with following options ...")
            echo("="*41)
            echo("")
            echo("Converter: '{}'".format(converter))
            echo("Template : '{}'".format(templatepath))
            echo("Xml file : '{}'".format(xmlpath))
            echo("Pdf file : '{}'".format(pdfpath))
            echo("Language : '{}'".format(tmoglob.lang_pt))
            echo("")
            echo("="*17)
            echo("Run converter ...")
            echo("="*17)
            echo("")

            # print status messages
            while True:
                line = p.stdout.readline()
                if not line:
                    break
                echo(line.rstrip())
                wx.GetApp().Yield(onlyIfNeeded=False)

            dlg.console.AcceptMouseInput(True)
            if tmoglob.opt["auto_close_print_status"]:
                def _close():
                    try:
                        if not dlg:
                            return
                        elif self.parent.FindFocus() != dlg.console:
                            dlg.OnClose(None)
                        else:
                            wx.CallLater(500, _close)
                    except:
                        pass
                wx.CallLater(500, _close)
        else:
            p = subprocess.Popen(args)


class PrintTemplate(PrintBase):
    def __init__(self, parent, title, data):
        # data = a [unsorted] list of Node objects
        super().__init__(parent, title, data)

    def _get_xmltext(self, template_head, atypes=set()):
        # separate between whole topnodes and selected nodes
        topnodes = set()  # meeting nodes
        selnodes = set()  # selected nodes
        for node in self.data:
            selnodes.add(node)
            if isinstance(node, tmodata.MNode):
                topnodes.add(node)
            else:
                topnodes.add(node.get_top())

        # collect containing students
        students = set()
        for topnode in topnodes:
            students.add(topnode.get_student())
            students.update(topnode.get_assistant_students())
            for subnode in topnode.iter_all():
                students.add(subnode.get_student())
                students.update(subnode.get_assistant_students())
        students.discard(tmodata.Student())  # remove empty student if exist!

        # xml adder
        xml = XMLBase([template_head.lstrip()])

        # build xml tree
        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns":XMLNS})

        # add project elements
        xml.add(r"project")
        attr = tmoglob.p.get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        # add student elements
        xml.add(r"students")
        for student in sorted(students):
            xml.add(r"student")
            attr = student.get_unique_attr()
            for key, value in attr:
                xml.add(key, value)
            xml.add(r"/student")
        xml.add(r"/students")

        # add meeting and its subnode elements
        def walk_node(node, level=0):
            #combi = node.get_as_combi()
            objtyp = node.get_objtype_str()
            attr = node.get_unique_attr()

            # check if selected and in allocation types
            selected = str(int(node in selnodes and
                (not atypes or node.typ in atypes)))

            xml.add(r"node", attr={"selected":selected, "typ":objtyp})
            for key, value in attr:
                if isinstance(value, list):
                    # create subelements if a list of tuples is given
                    xml.add(key)
                    for subkey, subvalue in value:
                        xml.add(subkey, subvalue)
                    xml.add(r"/{}".format(key))
                else:
                    # create the element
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

    #=========================================================================#

    def print_it(self, template="", whole_weeks=False, xml_output=False):
        stdtempdir = tmoglob.opt["print_stdtemp_dir"]
        usertempdir = tmoglob.opt["print_usertemp_dir"]
        atypes = set()

        # check existing of printing template
        if not self.data or whole_weeks:
            dlg = ChoiceDatesDialog(self.parent,
                _("Choose the printing range"), self.data)
            if dlg.ShowModal() != wx.ID_OK:
                return

            mindt, maxdt = dlg.GetMinMaxDate()
            dlg.Destroy()

            # get time bounded data
            self.data = tmoglob.p.meetings.get_nodes2period(mindt, maxdt)
            if not self.data:
                self._err_message(_("No printing data found!"))
                return

        # get the current template filename or an empty sting, if XML is ON
        if xml_output:
            template = ""
            templatepath = None
        elif not template:
            # collect templates; list like [(path, name, isstd), ..]
            templates = []
            for templ, name in tmoglob.std_templates:
                path = os.path.join(tmoglob.get_abs_dir(stdtempdir), templ)
                templates.append((path, name, True))
            for templ in tmoglob.get_files2dir(usertempdir, 1, r".*\.(xsl)$"):
                templates.append((templ, os.path.splitext(templ)[0], False))

            # open choice dialog
            dlg = ChoiceTemplateDialog(self.parent,
                _("Choose printing template"), templates)
            if dlg.ShowModal() != wx.ID_OK:
                return

            self.save_pdf2path = dlg.IsSavePdf2Path()  # update mode
            self.ign_fgbgcolors = dlg.IsIgnoreFgBgColors()  # update mode

            template = dlg.GetTemplatePath()
            atypes = set(dlg.GetATypes())
            dlg.Destroy()

        # check the template path
        if template:
            templatepath = os.path.join(tmoglob.get_abs_dir(usertempdir),
                template)
            if not os.path.isfile(templatepath):
                self._err_message(_("Printing template doesn't exist!"))
                return

        # detect name (standard name or basename of path)
        snames = dict((t.lower(), n) for t, n in tmoglob.std_templates)
        base = os.path.basename(template)
        templatename = os.path.splitext(snames.get(base.lower(), base))[0]

        # print template
        try:
            # form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD, atypes)
            # do print
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        except Exception as err:
            self._err_message(err)


class PrintCounselForm(PrintBase):
    def __init__(self, parent, title, data):
        # data = a list of tuples like [(name, dts2studies), ..]
        super().__init__(parent, title, data)

        # overwrite default values
        self.save_pdf2path = False

    def _get_xmltext(self, template_head):
        # xml adder
        xml = XMLBase([template_head.lstrip()])

        # build xml tree
        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns":XMLNS})

        # add project elements
        xml.add(r"project")
        attr = tmoglob.p.get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        # add student and study elements
        xml.add(r"students")
        for name, subdata in self.data:
            xml.add(r"student", attr={"name":name})
            xml.add(r"studies")
            for study in sorted(tmoglob.studies):
                xml.add(r"study", attr={"number":str(study)})
                xml.add(r"dates")
                edone = 0
                for dt, sdone, edone, linked_node in subdata.get(study, []):
                    edone += int(edone)
                    date = tmoglob.uts(dt, tmoglob.date_form_std)
                    xml.add(r"date", date, {"done":str(int(sdone))})

                xml.add(r"/dates")
                xml.add(r"edone_counter", str(edone))
                xml.add(r"/study")
            xml.add(r"/studies")
            xml.add(r"/student")
        xml.add(r"/students")

        xml.add(r"/tmodata")
        return "".join(xml.get_data())

    #=========================================================================#

    def print_it(self, template=r"stu-counselform.xsl"):
        stdtempdir = tmoglob.opt["print_stdtemp_dir"]
        templatepath = os.path.join(tmoglob.get_abs_dir(stdtempdir), template)
        templatename = _("Counsel Form")
        try:
            # form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD)
            # do print
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        except Exception as err:
            self._err_message(err)


class PrintStudents(PrintBase):
    def __init__(self, parent, title, data):
        # data = a list of students
        super().__init__(parent, title, data)

        # overwrite default values
        self.save_pdf2path = False

    def _get_xmltext(self, template_head):
        # xml adder
        xml = XMLBase([template_head.lstrip()])

        # build xml tree
        xml.add(r"")
        xml.add(r"tmodata", attr={"xmlns":XMLNS})

        # add project elements
        xml.add(r"project")
        attr = tmoglob.p.get_unique_attr()
        for key, value in attr:
            xml.add(key, value)
        xml.add(r"/project")

        # add student elements
        xml.add(r"students")
        for student in sorted(tmoglob.p.students):
            selected = str(int(student in self.data))
            xml.add(r"student", attr={"selected":selected})

            attr = student.get_unique_attr()
            for key, value in attr:
                xml.add(key, value)
            xml.add(r"/student")
        xml.add(r"/students")

        xml.add(r"/tmodata")
        return "".join(xml.get_data())

    #=========================================================================#

    def print_it(self, template=r"stu-list.xsl"):
        stdtempdir = tmoglob.opt["print_stdtemp_dir"]
        templatepath = os.path.join(tmoglob.get_abs_dir(stdtempdir), template)
        templatename = _("Students")
        try:
            # form xml text according to the given print data
            xmltext = self._get_xmltext(XMLHEAD)
            # do print
            self._print_xsl2pdf(templatepath, templatename, xmltext)
        except Exception as err:
            self._err_message(err)

#=============================================================================#


_columns = (
    # label, width, alignment, getter, [sorter]
    baselist.Column(_("Templates"), 200, 0,
        lambda a:a[1]),
    )

class TemplateListCtrl(baselist.BaseList):
    def __init__(self, parent):
        super().__init__(parent, _columns, True,
            style=wx.LC_REPORT|wx.LC_VIRTUAL|wx.LC_SINGLE_SEL|wx.LC_NO_HEADER)

        self.setResizeColumn(1)  # the real number; starts from one
        self.std_color = wx.Colour("Blue")

    #=========================================================================#

    def OnGetItemImage(self, item_id):
        return tmoimg.num(r"stylesheet")

    def OnGetItemAttr(self, item_id):
        data_id = self.itemIndexMap[item_id]
        data = self.itemDataMap[data_id]
        if data[2]:
            return self.GetItemAttr(item_id, self.std_color)
        else:
            return self.GetItemAttr(item_id, tmoglob.color_default)


last_template_choice = [0]
class ChoiceTemplateDialog(wx.Dialog):
    def __init__(self, parent, title, templates):
        super().__init__(parent, -1, title, (-1, -1), (400, 380),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.templates = templates  # list like [(path, name, isstd), ..]

        # create widgets
        self.printlist = TemplateListCtrl(self)
        self.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.OnOk, self.printlist)

        # typ row
        self.st2 = wx.StaticText(self, -1, _("Type:"))
        self.cb1 = BitmapComboBox(self, -1, "", size=(250, -1),
            style=wx.CB_READONLY)
        self.BuildATypeList(last_template_choice[0])

        bmp = tmoimg.bmp(r"sel-categories")
        self.but1 = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.but1.SetToolTip(
            _("Narrow down the printing assignment types (the result is also "
            "dependent to the choosen template)"))
        self.but1.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnSelectATypes, self.but1)

        # cb (options)
        self.checkb1 = wx.CheckBox(self, -1,
            _("Ignore foreground and background colors"))
        self.checkb1.SetValue(tmoglob.opt["ign_bg_fg_colors"])

        self.checkb2 = wx.CheckBox(self, -1,
            _("Save pdf output to specific path"))
        self.checkb2.SetValue(tmoglob.opt["save_pdf2path"])

        bmp = tmoimg.bmp(r"options-close")
        self.butOpt = wx.Button(self, -1, style=wx.BU_EXACTFIT)
        self.butOpt.SetToolTip(_("Show/hide special options"))
        self.butOpt.SetBitmap(bmp)
        self.Bind(wx.EVT_BUTTON, self.OnShowOptions, self.butOpt)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Print"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box30 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box30.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL|wx.TOP|wx.RIGHT, 5)
        self.Box30.Add(self.cb1, 1, wx.EXPAND|wx.TOP|wx.RIGHT, 2)
        self.Box30.Add(self.but1, 0, wx.ALIGN_CENTER_VERTICAL|wx.TOP, 2)

        self.Box50 = wx.BoxSizer(wx.VERTICAL)
        self.Box50.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.Box50.Add(self.checkb1, 0, wx.EXPAND|wx.ALL, 2)
        self.Box50.Add(self.checkb2, 0, wx.EXPAND|wx.ALL, 2)
        self.Box50.ShowItems(False)

        self.Box100 = wx.BoxSizer(wx.VERTICAL)
        self.Box100.Add(self.printlist, 1, wx.EXPAND|wx.LEFT|wx.RIGHT|wx.TOP, 3)
        self.Box100.Add(self.Box30, 0, wx.EXPAND|wx.LEFT|wx.RIGHT|wx.BOTTOM, 3)
        self.Box100.Add(self.Box50, 0, wx.EXPAND|wx.LEFT|wx.RIGHT, 3)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.butOpt, 0, wx.LEFT|wx.ALL, 5)
        self.Box200.Add(wx.Size(40, -1), 1, wx.EXPAND|wx.ALL, 5)
        self.Box200.Add(self.buttonOk, 0, wx.LEFT|wx.ALL, 5)
        self.Box200.Add(self.buttonClose, 0, wx.LEFT|wx.ALL, 5)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.EXPAND|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.SetMinSize(self.GetBestSize())

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

        # update list
        self.printlist.UpdateList(self.templates)

    #=========================================================================#

    def OnShowOptions(self, event):
        state = self.checkb1.IsShown()^1
        if state:
            self.butOpt.SetBitmap(tmoimg.bmp(r"options-open"))
        else:
            self.butOpt.SetBitmap(tmoimg.bmp(r"options-close"))
        self.Box50.ShowItems(state)
        self.Layout()
        self.Refresh()
        event.Skip()
        self.printlist.SetFocus()

    def OnSelectATypes(self, event):
        button = event.GetEventObject()

        # find current active allocation types
        categories = tmoglob.p.properties["categories"]
        active_atypes = tmoglob.tol_sorted(categories.get_active_atypes())
        active_atypes_str = [tmoglob.alloc_std_types.get(t, t)
            for t in active_atypes]

        # find current cbox selection
        curatypes = self.GetATypes()
        cursel = [i for i, t in enumerate(active_atypes) if t in curatypes]

        # define execution function after closing the popup window
        def _endfunc(sel):
            if cursel == sel:
                return
            atypes = [active_atypes[i] for i in sel]
            if atypes:
                tmoglob.update_history(tmoglob.opt["last_atypes"], atypes, 10)
            self.BuildATypeList(int(bool(atypes)))

        # show the popup right below or above the button
        pos, size = button.ClientToScreen((0, 0)), button.GetSize()
        win = checkdlg.CheckPopup(self, active_atypes_str, cursel,
            endfunc=_endfunc)
        win.Position(pos, (0, size.height))
        win.Popup()

    def BuildATypeList(self, sel=0):
        # clean print allocation types
        categories = tmoglob.p.properties["categories"]
        active_atypes = categories.get_active_atypes()
        clean_atypes = []
        for atypes in tmoglob.opt["last_atypes"]:
            if atypes:
                atypes_set = set(atypes)
                if atypes_set == atypes_set.intersection(active_atypes):
                    clean_atypes.append(atypes)
        tmoglob.opt["last_atypes"] = clean_atypes

        # build combo list items
        items = [""]  # <= always at start!
        for atypes in clean_atypes:
            items.append(", ".join(tmoglob.alloc_std_types.get(t, t)
                for t in atypes))

        # update combobox items
        self.cb1.Freeze()
        self.cb1.Clear()
        for item in items:
            self.cb1.Append(item, tmoimg.bmp(r"atype"), item)
        self.cb1.Select(sel)
        self.cb1.Thaw()
        self.printlist.SetFocus()

    def GetTemplatePath(self):
        item_id = self.printlist.GetFirstSelected()
        if item_id >= 0:
            return self.printlist.GetDataFromIndex(item_id)[0]
        return ""

    def GetATypes(self):
        sel = self.cb1.GetSelection()
        return sel and tmoglob.opt["last_atypes"][sel-1] or []

    def IsIgnoreFgBgColors(self):
        return bool(self.checkb1.GetValue())

    def IsSavePdf2Path(self):
        return bool(self.checkb2.GetValue())

    def OnOk(self, event):
        if self.GetTemplatePath():
            self.OnClose(event, wx.ID_OK)
        else:
            dlg = wx.MessageDialog(self,
                _("You must select a template!"),
                _("Information"), wx.OK|wx.ICON_INFORMATION)
            dlg.ShowModal()

    def OnClose(self, event, returnid=None):
        tmoglob.opt["dimensions"].save_dim(self)  # save dimension
        last_template_choice[0] = self.cb1.GetSelection()  # save last choice
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

#=============================================================================#

class ChoiceDatesDialog(wx.Dialog):
    def __init__(self, parent, title, printdata=[]):
        super().__init__(parent, -1, title, (-1, -1), (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent
        self.printdata = sorted(printdata, key=lambda o:o.get_dt())

        # determine low and high date, if there is data
        wxdtlow = wxdthigh = None
        if self.printdata:
            dlow = self.printdata[0].get_dt()
            dhigh = self.printdata[-1].get_dt()
            wxdtlow = tmoglob.conv_pydt2wxdt(dlow)
            wxdthigh = tmoglob.conv_pydt2wxdt(dhigh)

        # create widgets
        stbox1 = wx.StaticBox(self)

        self.st1 = wx.StaticText(self, -1, _("Print from:"))
        self.dpc1 = DatePickerCtrl(self, -1, style=wx.adv.DP_DROPDOWN)
        if wxdtlow:
            self.dpc1.SetValue(wxdtlow)

        self.st2 = wx.StaticText(self, -1, _("to:"))
        self.dpc2 = DatePickerCtrl(self, -1, style=wx.adv.DP_DROPDOWN)
        if wxdthigh:
            self.dpc2.SetValue(wxdthigh)

        # ok and cancel buttons
        self.buttonOk = wx.Button(self, wx.ID_OK, _("Ok"))
        self.buttonClose = wx.Button(self, wx.ID_CANCEL, _("Cancel"))

        # another events
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_BUTTON, self.OnOk, self.buttonOk)
        self.Bind(wx.EVT_BUTTON, self.OnClose, self.buttonClose)

        # sizer
        self.Box50 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box50.Add(self.st1, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box50.Add(self.dpc1, 0, wx.EXPAND|wx.RIGHT, 5)
        self.Box50.Add(self.st2, 0, wx.ALIGN_CENTER_VERTICAL|wx.RIGHT, 5)
        self.Box50.Add(self.dpc2, 0, wx.EXPAND|wx.RIGHT, 0)

        self.Box100 = wx.StaticBoxSizer(stbox1, wx.VERTICAL)
        self.Box100.Add(self.Box50, 0, wx.EXPAND|wx.ALL, 3)

        self.Box200 = wx.BoxSizer(wx.HORIZONTAL)
        self.Box200.Add(self.buttonOk, 1, wx.EXPAND|wx.ALL, 3)
        self.Box200.Add(self.buttonClose, 1, wx.EXPAND|wx.ALL, 3)

        self.BoxAll = wx.BoxSizer(wx.VERTICAL)
        self.BoxAll.Add(self.Box100, 1, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(wx.StaticLine(self), 0, wx.EXPAND|wx.ALL, 2)
        self.BoxAll.Add(self.Box200, 0, wx.ALIGN_RIGHT|wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        self.Fit()
        self.CenterOnParent()

    #=========================================================================#

    def GetMinMaxDate(self):
        wxdt1 = self.dpc1.GetValue()
        date1 = tmoglob.conv_wxdt2pydt(wxdt1)
        wxdt2 = self.dpc2.GetValue()
        date2 = tmoglob.conv_wxdt2pydt(wxdt2, 23, 59, 59)
        return date1, date2

    def OnOk(self, event):
        self.OnClose(event, wx.ID_OK)

    def OnClose(self, event, returnid=None):
        if self.parent:
            self.EndModal(returnid or event.GetId())
        else:
            self.Destroy()

#=============================================================================#

class ConsoleDlg(wx.Dialog):
    def __init__(self, parent, title):
        super().__init__(parent, -1, title, (-1, -1), (500, 300),
            style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER)
        self.SetIcon(wx.GetApp().GetTopWindow().GetIcon())

        self.parent = parent

        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_CHAR_HOOK, self.OnKeyAll)

        self.console = hhConsole.Console(self, "")

        self.BoxAll = wx.BoxSizer(wx.HORIZONTAL)
        self.BoxAll.Add(self.console, 1, wx.EXPAND|wx.ALL, 5)

        self.SetAutoLayout(True)
        self.SetSizer(self.BoxAll)
        self.Layout()

        # set last dimension
        tmoglob.opt["dimensions"].load_dim(self)

    def OnKeyAll(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            self.OnClose(None)
        event.Skip()

    def FitWindow2Text(self, charlength):
        diff = self.GetSize().width - self.console.GetSize().width
        width = self.console.GetTextExtent("W"*charlength)[0]
        w = min(width + diff + 15, 1000)
        h = int(w * 0.6)
        optsize = wx.Size(w, h)
        if self.GetSize() != optsize:
            self.SetSize(optsize)
        self.CenterOnParent()

    def OnClose(self, event):
        # save dimension
        tmoglob.opt["dimensions"].save_dim(self)
        self.Destroy()

if __name__ == '__main__' :
    pass

