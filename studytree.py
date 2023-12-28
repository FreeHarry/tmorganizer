# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        studytree.py
Author:      Hanöfner Harald
Created:     05.01.2010
Modified:    08.12.2016
Copyright:   (C) 2017 by Hanöfner
Licence:     GNU General Public License
Version:     1.0.0
OS:          Windows
===============================================================================

Usage:
Constructs the specific study treectrl for displaying the student study
overview and allows to execute some edit functions.

"""

import wx

import tmoglob
import tmodata
import tmoimg
import basetree


_columns = (
   # label, width, orientation, getter
    basetree.Column(_("Study"), 250, 0,
        lambda a:a.get_dt_str(tmoglob.date_form_std),
        bmp=r"study"),
    basetree.Column(_("Study closed"), 35, wx.ALIGN_CENTER,
        lambda a:a.is_sdone_checkmark(),
        bmp="sdone"),
    basetree.Column(_("Exercise done"), 35, wx.ALIGN_CENTER,
        lambda a:a.is_edone_checkmark(),
        bmp="edone"),
    )

#=============================================================================#

class TreeModel(basetree.BaseTreeModel):
    def __init__(self, data, columns):
        super().__init__(data, columns)

        self.lstudies = set()

    def HasContainerColumns(self, item):
        return False

    def GetAttr(self, item, col, attr):
        level = self.ItemToLevel(item)
        if level.pos == 1:
            if level.data in self.lstudies:
                attr.SetColour(tmoglob.color_inactive)
                return True
        elif level.pos == 2:
            color = level.data.get_textcolor()
            attr.SetColour(color)
            return True
        return False


class StudyTree(basetree.BaseTree):
    def __init__(self, parent):
        super().__init__(parent)

        self.CreateColumns(_columns)
        self.AssociateModel(TreeModel(basetree.Level(), _columns))

    def SetLockedStudies(self, lstudies):
        self.pymodel.lstudies = lstudies

    def UpdateTree(self, student=None):
        # get all dates to studies from student
        dts2studies = {}
        if student:
            dts2studies = student.get_dts2studies(tmoglob.p.meetings, True)

        # create the intermediate tree model structure
        lev0 = basetree.Level(0, container=True)
        for study in tmoglob.studies:
            # first level
            name = "%i. %s" % (study, tmoglob.studies[study])
            if study in self.pymodel.lstudies:
                img = tmoimg.num(r"study-locked")
            else:
                img = tmoimg.num(r"study")

            # on first level, data is an integer, represents the study number
            lev1 = basetree.Level(1, name, study, lev0, True, image=img)
            lev0.add_child(lev1)

            # second level
            dts = dts2studies.get(study, [])
            for dt, sdone, edone, linked_node in sorted(dts, key=lambda x:x[0]):
                name = ""  # always empty for study tree
                if linked_node:
                    img = tmoimg.num(r"jnode-std-link2")
                    node = linked_node  # get real node
                else:
                    img = tmoimg.num(r"jnode-std")
                    node = tmodata.JNode()    # build temporary node
                    node.study, node.sdone, node.edone = study, sdone, edone
                    node.dt = dt  # normally not a real jnode attribute!

                # on second level, data is a tmodata.JNode object
                lev2 = basetree.Level(2, name, node, lev1, False, image=img)
                lev1.add_child(lev2)

        self.pymodel.Recharge(lev0)
        self.ExpandAll()


if __name__ == "__main__":
    pass






