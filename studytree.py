# -*- coding: utf-8 -*-
"""
===============================================================================
Name:        studytree.py
Author:      Hanöfner Harald
Created:     04.11.2015
Modified:    22.07.2017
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
import datetime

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
        lambda a:tmoglob.sym_box_checked if a.sdone else tmoglob.sym_box,
        bmp="sdone"),
    basetree.Column(_("Exercise done"), 35, wx.ALIGN_CENTER,
        lambda a:tmoglob.sym_box_checked if a.edone else tmoglob.sym_box,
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
            if level.data.study in self.lstudies:
                attr.SetColour(tmoglob.color_passive)
                return True
        elif level.pos == 2:
            if level.data.node:
                color = level.data.node.get_textcolor()
            elif level.data.dt > datetime.datetime.today():
                color = tmoglob.color_future
            elif level.data.study and not level.data.sdone:
                color = tmoglob.color_study_undone  # used for a UNDONE study
            else:
                color = tmoglob.color_default
            attr.SetColour(color)
            return True
        return False


class StudyTreeData:
    def __init__(self, study, dt=None, sdone=False, edone=False, node=None):
        self.study = study
        self.dt = dt
        self.sdone = sdone
        self.edone = edone
        self.node = node

    def is_unlinked(self):
        return self.dt and not self.node

    def get_dt_str(self, form):
        if not self.dt:
            return
        return tmoglob.uts(self.dt, form)


class StudyTree(basetree.BaseTree):
    def __init__(self, parent):
        super().__init__(parent)

        self.CreateColumns(_columns)
        self.AssociateModel(TreeModel(basetree.Level(), _columns))

    def SetLockedStudies(self, lstudies):
        self.pymodel.lstudies = lstudies

    def UpdateTree(self, student=None):
        # get all dates to studies from student
        dts2studies, ostudies = {}, {}
        if student:
            dts2studies = student.get_dts2studies(tmoglob.p.meetings, True)
            ostudies = student.get_split_studies(dts2studies)[2]

        # create the intermediate tree model structure
        lev0 = basetree.Level(0, container=True)
        for study in tmoglob.studies:
            # first level
            name = "%i. %s" % (study, tmoglob.studies[study])
            if study in self.pymodel.lstudies:
                img = tmoimg.num(r"study-locked")
            elif student and study == student.nstudy:
                img = tmoimg.num(r"study-next")
            elif study in ostudies:
                img = tmoimg.num(r"study-open")   # used for a REAL OPEN study
            else:
                img = tmoimg.num(r"study")

            stdata = StudyTreeData(study)
            lev1 = basetree.Level(1, name, stdata, lev0, True, image=img)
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
                    node = None

                stdata = StudyTreeData(study, dt, sdone, edone, node)
                lev2 = basetree.Level(2, name, stdata, lev1, False, image=img)
                lev1.add_child(lev2)

        self.pymodel.Recharge(lev0)
        self.ExpandAll()


if __name__ == "__main__":
    pass






