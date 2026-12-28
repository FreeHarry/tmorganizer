"""A dialog to manage meeting models."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, override

import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, ui
from tmorganizer.core import modelfile, units
from tmorganizer.ui import baselist, imglib
from tmorganizer.ui.dialogs import mmodeleditdlg, renamedlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame

type ModelItem = tuple[str, units.MNode]  # name, model

COLUMNS = (
    baselist.Column(
        _("Name"),
        90,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d[0],
    ),
    baselist.Column(
        _("Type"),
        80,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d[1].get_mtyp_str(),
    ),
    baselist.Column(
        _("Title"),
        50,
        wx.LIST_FORMAT_LEFT,
        getter=lambda d: d[1].title,
    ),
    baselist.Column(
        _("Subnodes"),
        25,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: str(len(list(d[1]))),
    ),
    baselist.Column(
        _("Comment"),
        50,
        wx.LIST_FORMAT_CENTRE,
        getter=lambda d: d[1].comment,
    ),
)

# ============================================================================ #
# Model list


class MModelList(baselist.BaseList[ModelItem]):
    """List of the meeting models."""

    def __init__(self, parent: MModelManager) -> None:
        super().__init__(parent, COLUMNS, size=dlu(parent, (250, 105)))

        self.set_auto_resize_columns(0)

    # ========== #

    @override
    def OnGetItemImage(self, item: int) -> int:
        """Override the original wx method."""
        return imglib.pos(r"mnode")


# ============================================================================ #
# Manager


class MModelManager(wx.Dialog):
    """Dialog to manage and share meeting models."""

    def __init__(self, parent: BaseFrame | wx.Frame) -> None:
        super().__init__(
            parent,
            -1,
            _("Meeting model manager"),
            (-1, -1),
            (-1, -1),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.SetIcon(ui.get_main_frame().GetIcon())

        self.parent = parent
        self.is_modify = False

        self.modellist = MModelList(self)
        self.modellist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.edit_item)

        # Buttons

        self.tb1 = wx.ToolBar(self, -1, style=wx.TB_FLAT | wx.TB_NODIVIDER)

        bmp = imglib.bundle(r"add")
        item = self.tb1.AddTool(-1, "", bmp, _("Add new meeting model"))
        self.Bind(wx.EVT_TOOL, self.add_item, item)

        bmp = imglib.bundle(r"copy")
        item = self.tb1.AddTool(-1, "", bmp, _("Copy meeting model"))
        self.Bind(wx.EVT_TOOL, self.copy_item, item)

        bmp = imglib.bundle(r"rename")
        item = self.tb1.AddTool(-1, "", bmp, _("Rename meeting model"))
        self.Bind(wx.EVT_TOOL, self.rename_item, item)

        bmp = imglib.bundle(r"edit")
        item = self.tb1.AddTool(-1, "", bmp, _("Edit meeting model"))
        self.Bind(wx.EVT_TOOL, self.edit_item, item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"delete")
        item = self.tb1.AddTool(-1, "", bmp, _("Delete meeting models"))
        self.Bind(wx.EVT_TOOL, self.delete_items, item)

        self.tb1.AddSeparator()

        bmp = imglib.bundle(r"import")
        item = self.tb1.AddTool(-1, "", bmp, _("Import meeting model"))
        self.Bind(wx.EVT_TOOL, self.import_item, item)

        bmp = imglib.bundle(r"export")
        item = self.tb1.AddTool(-1, "", bmp, _("Export meeting models"))
        self.Bind(wx.EVT_TOOL, self.export_items, item)

        self.tb1.Realize()

        self.btn_close = wx.Button(self, wx.ID_CANCEL, _("Close"))

        # Other events
        self.Bind(wx.EVT_CLOSE, self.close_window)
        self.Bind(wx.EVT_BUTTON, self.close_window, self.btn_close)
        self.Bind(wx.EVT_CHAR_HOOK, self.key_stroke)

        # Sizing
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.modellist, 1, wx.EXPAND | wx.ALL, 0)

        sizer2 = wx.BoxSizer(wx.HORIZONTAL)
        sizer2.Add(self.tb1, 0, wx.EXPAND | wx.RIGHT, 20)
        sizer2.Add(wx.Size(40, -1), 1, wx.EXPAND | wx.RIGHT, 0)
        sizer2.Add(self.btn_close, 0, wx.LEFT | wx.RIGHT, 0)

        sizer3 = wx.BoxSizer(wx.VERTICAL)
        sizer3.Add(sizer, 1, wx.EXPAND | wx.ALL, 2)
        sizer3.Add(sizer2, 0, wx.EXPAND | wx.ALL, 2)

        self.SetAutoLayout(True)
        self.SetSizerAndFit(sizer3)
        self.Layout()

        conf.opt["dimensions"].load_dim(self)

        wx.CallAfter(self.update_list)

    # ========== #

    def key_stroke(self, evt: wx.KeyEvent) -> None:
        """Handle Del (delete), F2 (rename) and F5 (reload)."""
        key = evt.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.delete_items(None)
        elif key == wx.WXK_F2:
            self.rename_item(None)
        elif key == wx.WXK_F5:
            self.update_list()
        else:
            evt.Skip()  # not for handled keys: GTK would send them again

    def edit_item(self, evt: wx.CommandEvent | None) -> None:
        """Edit the selected model."""
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

        item_id, (name, _mnode) = sel[0]
        if self.edit_model(name):
            mnode = conf.get_active_project().mmodels.models[name]
            self.modellist.set_data_to_index(item_id, (name, mnode))
            self.modellist.RefreshItem(item_id)

    def add_item(self, evt: wx.CommandEvent | None) -> None:
        """Add an empty meeting model and edit it."""
        title = _("Add model")

        dlg = renamedlg.NameDialog(self, title, _("New"))
        if dlg.ShowModal() == wx.ID_OK:
            name = dlg.get_value()
            if not self.is_name_existing(name):
                mnode = units.MNode()
                mnode.mtyp = name
                conf.get_active_project().mmodels.models[name] = mnode
                self.edit_model(name)
                self.append_model(name)

        dlg.Destroy()

    def copy_item(self, evt: wx.CommandEvent | None) -> None:
        """Copy the selected model under a new name; the type stays."""
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

        name, mnode = sel[0][1]
        mmodels = conf.get_active_project().mmodels
        dlg = renamedlg.NameDialog(
            self, _("Copy meeting model"), mmodels.get_copy_name(name)
        )
        while dlg.ShowModal() == wx.ID_OK:
            newname = dlg.get_value()
            if not self.is_name_existing(newname):
                mmodels.models[newname] = mnode.get_deepcopy()
                self.append_model(newname)
                break
        dlg.Destroy()

    def import_item(self, evt: wx.CommandEvent | None) -> None:
        """Let the user add a supplied model or one from files."""
        popupmenu = wx.Menu()
        for path, name in modelfile.get_default_files().items():
            item = popupmenu.Append(-1, name)
            self.Bind(
                wx.EVT_MENU, lambda _evt, path=path: self.add_file(path), item
            )
        popupmenu.AppendSeparator()
        item = popupmenu.Append(-1, _("From file..."))
        self.Bind(wx.EVT_MENU, self.import_files, item)
        self.PopupMenu(popupmenu)
        popupmenu.Destroy()

    def import_files(self, evt: wx.CommandEvent | None) -> None:
        """Add the models of the files the user chooses."""
        dlg = wx.FileDialog(
            self,
            _("Import meeting model"),
            wildcard=ubase.get_fd_wildcards("MODEL", "ALL"),
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE,
        )
        if dlg.ShowModal() == wx.ID_OK:
            for path in dlg.GetPaths():
                self.add_file(Path(path))
        dlg.Destroy()

    def export_items(self, evt: wx.CommandEvent | None) -> None:
        """Save each selected model to a file.

        The user chooses the file of a single model, or the folder of several.
        """
        models = [
            data for _id, data in self.modellist.get_selections_data_tuple()
        ]
        if not models:
            return

        files = modelfile.get_file_names([name for name, _mnode in models])
        if len(models) == 1:
            paths = self.ask_export_file(files[0])
        else:
            paths = self.ask_export_folder(files)
        try:
            for path, (name, mnode) in zip(paths, models, strict=False):
                modelfile.write_model(path, name, mnode)
        except OSError as err:
            self.show_error(str(err))

    def rename_item(self, evt: wx.CommandEvent | None) -> None:
        """Rename the selected model.

        If the model gave a meeting type its name, the type is renamed in all
        models, meetings and blockers, too.
        """
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

        item_id, (oldname, mnode) = sel[0]

        dlg = renamedlg.NameDialog(self, _("Rename meeting model"), oldname)
        if dlg.ShowModal() == wx.ID_OK:
            newname = dlg.get_value()
            if newname != oldname and not self.is_name_existing(newname):
                project = conf.get_active_project()
                models = project.mmodels.models
                models[newname] = models.pop(oldname)
                if mnode.mtyp == oldname:
                    for model in models.values():
                        if model.mtyp == oldname:
                            model.mtyp = newname
                    project.meetings.change_type(oldname, newname)
                    project.mblocker.change_type(oldname, newname)
                self.modellist.set_data_to_index(item_id, (newname, mnode))
                self.modellist.Refresh()
                self.is_modify = True  # mark modification
        dlg.Destroy()

    def delete_items(self, evt: wx.CommandEvent | None) -> None:
        """Delete the selected models.

        A user-defined type is deleted with its last model and its blockers.
        Its meetings lose the type, unless there is already one without type at
        the same time.
        """
        sel = self.modellist.get_selections_data_tuple()
        if not sel:
            return

        msg = ngettext(
            "Delete the model?", "Delete {num} models?", len(sel)
        ).format(num=len(sel))
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Delete?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_INFORMATION,
        )
        if msgdlg.ShowModal() == wx.ID_YES:
            self.modellist.Freeze()
            mtyps = set()
            while sel:
                item_id, (name, mnode) = sel.pop(-1)
                self.modellist.delete_virtual_item(item_id)
                if isinstance(mnode.mtyp, str):
                    mtyps.add(mnode.mtyp)
                conf.get_active_project().mmodels.models.pop(name)
            self.modellist.Thaw()
            self.modellist.Refresh()

            mtyps.difference_update(
                conf.get_active_project().mmodels.get_types()
            )
            meetings = conf.get_active_project().meetings
            for mtyp in sorted(mtyps):
                meetings.change_type(mtyp, 0)

            # Drop their blockers; type 0 would block all meetings.
            blockers = conf.get_active_project().mblocker.blockers
            for block_id in list(blockers):
                if block_id[0] in mtyps:
                    del blockers[block_id]
            conf.get_active_project().mblocker.update_core_buffers()

            self.is_modify = True  # mark modification

    def close_window(
        self,
        evt: wx.Event | None,
        returnid: int | None = None,
    ) -> None:
        """Save the size and end the dialog with ``returnid``."""
        conf.opt["dimensions"].save_dim(self)  # save dimension
        if self.parent:
            self.EndModal(returnid or (evt.GetId() if evt else wx.ID_CANCEL))
        else:
            self.Destroy()

    # ========== #

    def update_list(self) -> None:
        """Fill the list with the models."""
        data = sorted(conf.get_active_project().mmodels.models.items())
        self.modellist.update_list(data)
        self.modellist.SetFocus()

    def append_model(self, name: str) -> None:
        """Show the new model ``name`` in the list."""
        mnode = conf.get_active_project().mmodels.models[name]
        self.modellist.append_virtual_item((name, mnode))
        self.is_modify = True  # mark modification

    def add_file(self, path: Path) -> None:
        """Add the model of a file, with a counter if its name is used."""
        try:
            name, mnode = modelfile.read_model(path)
        except (OSError, ValueError) as err:
            self.show_error(str(err))
            return
        project = conf.get_active_project()
        name = project.mmodels.get_free_name(name)
        project.mmodels.models[name] = mnode
        project.properties["categories"].add_atypes(mnode)
        self.append_model(name)

    def ask_export_file(self, file: str) -> list[Path]:
        """Let the user choose where to save ``file``; empty if cancelled."""
        dlg = wx.FileDialog(
            self,
            _("Export meeting model"),
            defaultFile=file,
            wildcard=ubase.get_fd_wildcards("MODEL"),
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
        )
        paths = [Path(dlg.GetPath())] if dlg.ShowModal() == wx.ID_OK else []
        dlg.Destroy()
        return paths

    def ask_export_folder(self, files: list[str]) -> list[Path]:
        """Let the user choose the folder for ``files``.

        Return their paths; empty if cancelled or if existing files shall not be
        overwritten.
        """
        dlg = wx.DirDialog(self, _("Export meeting models"))
        folder = Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None
        dlg.Destroy()
        if folder is None:
            return []

        paths = [folder / file for file in files]
        existing = [path.name for path in paths if path.exists()]
        if existing:
            msg = _("These files exist already:") + "\n" + "\n".join(existing)
            msgdlg = wx.MessageDialog(
                self,
                msg,
                _("Overwrite?"),
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
            )
            if msgdlg.ShowModal() != wx.ID_YES:
                return []
        return paths

    def edit_model(self, name: str) -> bool:
        """Let the user edit model ``name``; return whether it was changed."""
        mmodels = conf.get_active_project().mmodels.models
        dlg = mmodeleditdlg.MModelEditDialog(self, name, mmodels[name])
        changed = dlg.ShowModal() == wx.ID_OK and dlg.is_modify
        if changed:
            model = dlg.get_model()
            model.mtyp = mmodels[name].mtyp  # not to be changed there
            mmodels[name] = model
            self.is_modify = True  # mark modification
        dlg.Destroy()
        return changed

    def is_name_existing(self, name: str) -> bool:
        """Return `True` and tell the user, if model ``name`` exists."""
        if name not in conf.get_active_project().mmodels.models:
            return False
        self.show_error(_("The item exists already!"))
        return True

    def show_error(self, msg: str) -> None:
        """Show ``msg`` in an error message dialog."""
        msgdlg = wx.MessageDialog(self, msg, _("Error"), wx.OK | wx.ICON_ERROR)
        msgdlg.ShowModal()
