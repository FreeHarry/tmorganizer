"""Tests for the topic catalogue dialogs."""

import pytest
import wx

from tests import factory
from tests.conftest import Modals, fake
from tmorganizer import conf
from tmorganizer.core import project, units
from tmorganizer.ui.dialogs import topicdlg

# ============================================================================ #
# Helpers


def talk(proj: project.Project) -> units.Node:
    """Return the public talk of the sample weekend meeting."""
    weekend = next(m for m in proj.meetings if m.mtyp == factory.WEEKEND)
    return weekend.children[0]


def topics(dlg: topicdlg.TopicChoiceDialog) -> list[str]:
    """Return the topics the dialog lists."""
    return [d.topic for d in dlg.topiclist.get_all_data()]


# ============================================================================ #
# Tests


def test_topic_choice_counts_by_title_id(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = topicdlg.TopicChoiceDialog(frame, talk(proj))
    assert topics(dlg) == factory.TOPICS["Public talks"]
    joy = next(d for d in dlg.topiclist.get_all_data() if d.idn == 2)
    assert joy.number == 1
    assert joy.get_max_date_str()
    assert joy.get_dates_str()
    dlg.topiclist.select_names("Joy in giving", col=1)
    dlg.topic_sel_changed(fake(wx.ListEvent))
    assert dlg.nodelist.GetItemCount() == 1
    assert dlg.get_selected_topic() == "Joy in giving"
    assert dlg.get_selected_topic_id() == 2
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert modals.ended[-1] == wx.ID_OK
    dlg.Destroy()


def test_topic_choice_search_and_contexts(
    frame: wx.Frame, proj: project.Project
) -> None:
    dlg = topicdlg.TopicChoiceDialog(frame, talk(proj))
    dlg.searchc1.ChangeValue("pea")
    dlg.update_topic_list()
    assert topics(dlg) == ["Peace"]
    dlg.searchc1.ChangeValue("")
    for sel in range(dlg.cmb1.GetCount()):
        dlg.cmb1.SetSelection(sel)
        dlg.meeting_context_sel_changed(fake(wx.CommandEvent))
    dlg.topic_category_sel_changed(fake(wx.CommandEvent))
    assert dlg.get_selected_topic() == talk(proj).title
    dlg.Destroy()


def test_topic_choice_without_matches_keeps_title(
    frame: wx.Frame, proj: project.Project
) -> None:
    node = units.JNode("Peace")
    node.title_id = 3
    dlg = topicdlg.TopicChoiceDialog(frame, node)
    dlg.searchc1.ChangeValue("nothing")
    dlg.update_topic_list()
    assert topics(dlg) == []
    assert dlg.get_selected_topic() == "Peace"
    assert dlg.get_selected_topic_id() == 3
    dlg.Destroy()


@pytest.mark.parametrize(("search", "joker"), [("", True), ("joy", False)])
def test_topic_choice_joker_title(
    frame: wx.Frame, proj: project.Project, search: str, joker: bool
) -> None:
    node = units.JNode(conf.JOKER)
    dlg = topicdlg.TopicChoiceDialog(frame, node)
    dlg.searchc1.ChangeValue(search)
    dlg.update_topic_list()
    idns = [d.idn for d in dlg.topiclist.get_all_data()]
    assert (conf.JOKER in idns) is joker
    assert all(isinstance(i, int) for i in idns if i != conf.JOKER)
    dlg.Destroy()


def test_topic_list_dialog_only_closes(
    frame: wx.Frame, proj: project.Project, modals: Modals
) -> None:
    dlg = topicdlg.TopicListDialog(frame, talk(proj))
    dlg.commit(fake(wx.CommandEvent, GetId=wx.ID_OK))
    assert not modals.ended
    dlg.close_window(fake(wx.CommandEvent, GetId=wx.ID_CANCEL))
    assert modals.ended[-1] == wx.ID_CANCEL
    assert conf.opt["tdlg/categorySel"] == "Public talks"
    dlg.Destroy()
