"""A dialog to manage meeting models."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, override

import wx
from ablib.ui.scaling import dlu

from tmorganizer import conf, i18n, ui
from tmorganizer.core import mmodelfile, units
from tmorganizer.ui import baselist, imglib
from tmorganizer.ui.dialogs import mmodeleditdlg, renamedlg
from tmorganizer.utils import ubase

if TYPE_CHECKING:
    from tmorganizer.ui.mainwin import BaseFrame

type MModelItem = tuple[str, units.MNode]  # name, model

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


class MModelList(baselist.BaseList[MModelItem]):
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

        self.mmodellist = MModelList(self)
        self.mmodellist.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.edit_item)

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
        sizer.Add(self.mmodellist, 1, wx.EXPAND | wx.ALL, 0)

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
        sel = self.mmodellist.get_selections_data_tuple()
        if not sel:
            return

        item_id, (name, _mnode) = sel[0]
        if self.edit_mmodel(name):
            mnode = conf.get_active_project().mmodels.models[name]
            self.mmodellist.set_data_to_index(item_id, (name, mnode))
            self.mmodellist.RefreshItem(item_id)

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
                self.edit_mmodel(name)
                self.append_mmodel(name)

        dlg.Destroy()

    def copy_item(self, evt: wx.CommandEvent | None) -> None:
        """Copy the selected model under a new name; the type stays."""
        sel = self.mmodellist.get_selections_data_tuple()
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
                self.append_mmodel(newname)
                break
        dlg.Destroy()

    def import_item(self, evt: wx.CommandEvent | None) -> None:
        """Let the user add a supplied model or one from files."""
        popupmenu = wx.Menu()
        for file in mmodelfile.get_default_files():
            item = popupmenu.Append(-1, file.name)
            self.Bind(
                wx.EVT_MENU,
                lambda _evt, path=file.path: self.add_file(path),
                item,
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
            wildcard=ubase.get_fd_wildcards("MMODEL", "ALL"),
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
        mmodels = [
            data for _id, data in self.mmodellist.get_selections_data_tuple()
        ]
        if not mmodels:
            return

        files = mmodelfile.get_file_names([name for name, _mnode in mmodels])
        if len(mmodels) == 1:
            paths = self.ask_export_file(files[0])
        else:
            paths = self.ask_export_folder(files)
        try:
            for path, (name, mnode) in zip(paths, mmodels, strict=False):
                mmodelfile.write_mmodel(path, name, mnode)
        except OSError as err:
            self.show_error(_("Export failed with error:") + f"\n{err}")

    def rename_item(self, evt: wx.CommandEvent | None) -> None:
        """Rename the selected model.

        If the model gave a meeting type its name, the type is renamed in all
        models, meetings and blockers, too.
        """
        sel = self.mmodellist.get_selections_data_tuple()
        if not sel:
            return

        item_id, (oldname, mnode) = sel[0]

        dlg = renamedlg.NameDialog(self, _("Rename meeting model"), oldname)
        if dlg.ShowModal() == wx.ID_OK:
            newname = dlg.get_value()
            if newname != oldname and not self.is_name_existing(newname):
                project = conf.get_active_project()
                mmodels = project.mmodels.models
                mmodels[newname] = mmodels.pop(oldname)
                if mnode.mtyp == oldname:
                    for mmodel in mmodels.values():
                        if mmodel.mtyp == oldname:
                            mmodel.mtyp = newname
                    project.meetings.change_type(oldname, newname)
                    project.mblocker.change_type(oldname, newname)
                self.mmodellist.set_data_to_index(item_id, (newname, mnode))
                self.mmodellist.Refresh()
                self.is_modify = True  # mark modification
        dlg.Destroy()

    def delete_items(self, evt: wx.CommandEvent | None) -> None:
        """Delete the selected models.

        A user-defined type is deleted with its last model and its blockers.
        Its meetings lose the type, unless there is already one without type at
        the same time.
        """
        sel = self.mmodellist.get_selections_data_tuple()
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
            self.mmodellist.Freeze()
            mtyps = set()
            while sel:
                item_id, (name, mnode) = sel.pop(-1)
                self.mmodellist.delete_virtual_item(item_id)
                if isinstance(mnode.mtyp, str):
                    mtyps.add(mnode.mtyp)
                conf.get_active_project().mmodels.models.pop(name)
            self.mmodellist.Thaw()
            self.mmodellist.Refresh()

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
        self.mmodellist.update_list(data)
        self.mmodellist.SetFocus()

    def append_mmodel(self, name: str) -> None:
        """Show the new model ``name`` in the list."""
        mnode = conf.get_active_project().mmodels.models[name]
        self.mmodellist.append_virtual_item((name, mnode))
        self.is_modify = True  # mark modification

    def add_file(self, path: Path) -> None:
        """Add the model of a file, with a counter if its name is used."""
        try:
            file = mmodelfile.MModelFile(path)
            mmodel = file.get_mmodel()
        except (OSError, ValueError) as err:
            self.show_error(
                _("Import failed with error:") + f"\n{i18n.get_error_text(err)}"
            )
            return
        project = conf.get_active_project()
        name = project.mmodels.get_free_name(file.name)
        project.mmodels.models[name] = mmodel
        project.properties["categories"].add_atypes(mmodel)
        self.append_mmodel(name)

    def ask_export_file(self, file: str) -> list[Path]:
        """Let the user choose where to save ``file``.

        Return its path with suffix; empty if cancelled or if an existing file
        shall not be overwritten.
        """
        dlg = wx.FileDialog(
            self,
            _("Export meeting model"),
            defaultFile=file,
            wildcard=ubase.get_fd_wildcards("MMODEL"),
            style=wx.FD_SAVE,
        )
        path = dlg.GetPath() if dlg.ShowModal() == wx.ID_OK else ""
        dlg.Destroy()
        if not path:
            return []

        # GTK adds no suffix
        if Path(path).suffix.lower() != ".json":
            path += ".json"  # not with_suffix(): the name may contain dots
        paths = [Path(path)]
        return paths if self.confirm_overwriting(paths) else []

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
        return paths if self.confirm_overwriting(paths) else []

    def confirm_overwriting(self, paths: list[Path]) -> bool:
        """Return whether ``paths`` can be written; ask if some exist."""
        existing = [path.name for path in paths if path.exists()]
        if not existing:
            return True
        msg = _("These files exist already:") + "\n" + "\n".join(existing)
        msgdlg = wx.MessageDialog(
            self,
            msg,
            _("Overwrite?"),
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
        )
        return msgdlg.ShowModal() == wx.ID_YES

    def edit_mmodel(self, name: str) -> bool:
        """Let the user edit model ``name``; return whether it was changed."""
        mmodels = conf.get_active_project().mmodels.models
        dlg = mmodeleditdlg.MModelEditDialog(self, name, mmodels[name])
        changed = dlg.ShowModal() == wx.ID_OK and dlg.is_modify
        if changed:
            mmodel = dlg.get_mmodel()
            mmodel.mtyp = mmodels[name].mtyp  # not to be changed there
            mmodels[name] = mmodel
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
