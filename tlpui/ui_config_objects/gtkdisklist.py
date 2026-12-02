"""Disk settings UI widget."""

from gi.repository import Gtk

from collections import OrderedDict
from ..uihelper import get_theme_image
from .. import mainui
from .. import file
from .. import settings
from .. import settingshelper


def create_list(configname: str, window: Gtk.Window) -> Gtk.Box:
    """Create disk list button."""
    tlpobject = settings.tlpconfig[configname]
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    label = Gtk.Label(tlpobject.get_value())
    label.set_width_chars(len(tlpobject.get_value()) + 5)

    button = Gtk.Button(label=' Edit', image=get_theme_image('edit-symbolic', Gtk.IconSize.BUTTON))
    button.connect('clicked', edit_list, window)
    button.set_always_show_image(True)

    box.pack_start(label, False, False, 0)
    box.pack_start(button, False, False, 12)
    return box


def edit_list(self: Gtk.Button, window: Gtk.Window):
    """Create disk list view."""
    notebook = Gtk.Notebook()
    notebook.set_tab_pos(Gtk.PositionType.TOP)

    configranges = get_disk_config_ranges()
    existingdisks = read_existing_disk_config(configranges)

    disks = OrderedDict()
    keeps = OrderedDict()
    disklist = settingshelper.exec_command(["tlp", "diskid"])
    for line in disklist.splitlines():
        diskid = line.split(':')[0].lstrip().rstrip()

        diskvalues = get_disk_values(diskid, existingdisks, configranges)
        defaultvalues = diskvalues[0]
        keepvalues = diskvalues[1]

        notebookgrid = Gtk.Grid()
        notebookgrid.set_row_homogeneous(True)
        notebookgrid.set_column_spacing(12)

        configheaderlabel = Gtk.Label(label='Config', halign=Gtk.Align.START)
        valuelabel = Gtk.Label(label='Value', halign=Gtk.Align.START)
        keeplabel = Gtk.Label(label='Hardware default', halign=Gtk.Align.START)

        diskcontrols = OrderedDict()
        diskkeeps = OrderedDict()
        for row, (configid, values) in enumerate(configranges.items(), start=1):
            settinglabel = Gtk.Label(label=configid, halign=Gtk.Align.START)
            if configid == 'DISK_IOSCHED':
                configwidget = create_selectbox(values, defaultvalues[configid])
            else:
                configwidget = create_spinbutton(values, int(defaultvalues[configid]))
            keepwidget = create_keep(configwidget, keepvalues[configid])

            notebookgrid.attach(settinglabel, 1, row, 1, 1)
            notebookgrid.attach(configwidget, 2, row, 1, 1)
            notebookgrid.attach(keepwidget, 3, row, 1, 1)
            diskcontrols[configid] = configwidget
            diskkeeps[configid] = keepwidget

        notebookgrid.attach(Gtk.Label(' '), 0, 0, 1, 1)
        notebookgrid.attach(configheaderlabel, 1, 0, 1, 1)
        notebookgrid.attach(valuelabel, 2, 0, 1, 1)
        notebookgrid.attach(keeplabel, 3, 0, 1, 1)
        notebookgrid.attach(Gtk.Label(' '), 4, 0, 1, 1)

        notebooklabel = Gtk.Label(diskid)
        notebook.append_page(notebookgrid, notebooklabel)

        disks[diskid] = diskcontrols
        keeps[diskid] = diskkeeps

    dialog = Gtk.Dialog('Disk devices', window, 0, (
        Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
        Gtk.STOCK_OK, Gtk.ResponseType.OK
    ))

    contentarea = dialog.get_content_area()
    contentarea.set_spacing(6)
    contentarea.add(notebook)

    dialog.show_all()

    response = dialog.run()
    if response == Gtk.ResponseType.OK:
        set_tlp_value('DISK_DEVICES', ' '.join(disks))
        configvalues = {configid: [] for configid in configranges}
        for diskid, widgets in disks.items():
            for configid, widget in widgets.items():
                if configid == 'DISK_IOSCHED':
                    value = widget.get_active_text()
                else:
                    value = str(widget.get_value_as_int())
                configvalues[configid].append(get_keep_value(keeps[diskid][configid], value))

        for configid, values in configvalues.items():
            set_tlp_value(configid, ' '.join(values))

        mainui.load_tlp_config(self, window, False)

    dialog.destroy()


def get_keep_value(keep: Gtk.CheckButton, value: str):
    """Set keep value."""
    return 'keep' if keep.get_active() else value


def set_tlp_value(configname: str, value: str):
    """Store applied config changes."""
    settings.tlpconfig[configname].set_value(value)


def get_disk_values(diskid: str, existingdisks: OrderedDict, configranges: OrderedDict):
    """Read disk value config."""
    defaultvalues = OrderedDict()
    keepvalues = OrderedDict()
    for configid in configranges:
        if configid == 'DISK_IOSCHED':
            defaultvalues[configid] = 'cfq'
        elif configid.startswith('DISK_APM_LEVEL'):
            defaultvalues[configid] = '254' if configid.endswith(('_ON_AC', '_ON_PRF')) else '128'
        else:
            defaultvalues[configid] = '0'
        keepvalues[configid] = False

    if diskid in existingdisks.keys():
        existingvalues = existingdisks[diskid]
        for configid, value in existingvalues.items():
            if value == 'keep':
                keepvalues[configid] = True
            elif value:
                defaultvalues[configid] = value
    return defaultvalues, keepvalues


def create_keep(gtkwidget: Gtk.Widget, isactive: bool):
    """Create toggle for keep setting."""
    checkbutton = Gtk.CheckButton(halign=Gtk.Align.CENTER)
    if isactive:
        checkbutton.set_active(True)
        gtkwidget.set_opacity(0.3)

    checkbutton.connect('toggled', on_button_toggled, gtkwidget)
    return checkbutton


def on_button_toggled(self: Gtk.CheckButton, gtkwidget: Gtk.Widget):
    """Change visibility on toggle."""
    if self.get_active():
        gtkwidget.set_opacity(0.3)
    else:
        gtkwidget.set_opacity(1)


def create_spinbutton(values: str, configvalue: str):
    """Create value selector."""
    valuerange = values.split('-')
    adjustment = Gtk.Adjustment(0, float(valuerange[0]), float(valuerange[1]), 1, 10, 0)

    spinbutton = Gtk.SpinButton()
    spinbutton.set_numeric(True)
    spinbutton.set_adjustment(adjustment)
    spinbutton.set_value(float(configvalue))
    return spinbutton


def create_selectbox(values: str, configvalue: str):
    """Create select box."""
    combobox = Gtk.ComboBoxText()
    selectitems = values.split(',')

    countid = 0
    selectid = 0

    for item in selectitems:
        combobox.append_text(item)
        if item in configvalue:
            selectid = countid
        countid += 1

    combobox.set_active(selectid)
    return combobox


def read_existing_disk_config(configranges: OrderedDict) -> OrderedDict:
    """Fetch disk config from TLP."""
    devices = settings.tlpconfig['DISK_DEVICES'].get_value().split()
    valuesbyconfig = {
        configid: settings.tlpconfig[configid].get_value().split()
        for configid in configranges
    }

    existingdiskconfig = OrderedDict()
    for index, device in enumerate(devices):
        existingdiskconfig[device] = OrderedDict()
        for configid, values in valuesbyconfig.items():
            if index < len(values):
                existingdiskconfig[device][configid] = values[index]

    return existingdiskconfig


def get_disk_config_ranges():
    """Get setting ranges for disk configs."""
    configranges = OrderedDict()

    categories = file.get_yaml_schema_object('categories')
    for category in categories:
        if category['name'] != 'Disks':
            continue

        for config in category['configs']:
            if config.get('group') in ('DISK_APM_LEVEL', 'DISK_SPINDOWN_TIMEOUT'):
                for item in config['ids']:
                    configranges[item['id']] = item['values']
            elif config.get('id') == 'DISK_IOSCHED':
                configranges[config['id']] = config['values']

    return configranges
