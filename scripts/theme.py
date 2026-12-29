# SPDX-License-Identifier: GPL-3.0-or-later
"""Interface themes. `C` holds the colors in use."""
from types import SimpleNamespace

_DARK = dict(
    name="Dark", dark=True, cards=False, grid="", weight=400, bold=600, radius=6, outline=0,
    title_bar="#171923", center="#2a2d3a", sidebar="#222531", footer="#1b1e28", panel="#222531",
    dialog="#222531", card="transparent", card_border="transparent",
    inner="#1b1e28", inner_border="#1b1e28", virtual_border="#383d50",
    # texts on the window, and on cards and dialogs
    text="#dde1ec", strong="#f3f5fb", muted="#9aa2b6",
    card_text="#dde1ec", card_strong="#f3f5fb", card_muted="#9aa2b6", error="#fa777c",
    # inputs and unselected buttons
    field="#171923", field_text="#dde1ec", field_muted="#9aa2b6", field_border="#4a5066",
    selected="#4f6fdc", selected_text="#ffffff",
    item="transparent", item_hover="#2c303f", item_selected="#383d50", item_selected_text="#ffffff",
    fold="transparent", fold_text="#9aa2b6", fold_hover="#dde1ec",
    primary="#4f6fdc", primary_hover="#3f5bbd", primary_text="#ffffff", primary_border="#4f6fdc",
    option="#383d50", option_hover="#4a5066", option_text="#dde1ec",
    round="#222531", round_hover="#383d50", round_icon="#dde1ec",
    round_selected="#ffffff", round_selected_icon="#171923", round_disabled="#262936",
    disabled="#5d647a", hover="#383d50",
    track="#4a5066", fill="#4f6fdc", handle="#ffffff", handle_border="", switch_off="#7f879b",
    switch_on="#23a55a", switch_on_knob="#ffffff", virtual_on="#23a55a",
    divider="#353a4b", scroll="#171923", focus="#6cb6ff",
    menu="#10121a", menu_text="#dde1ec", menu_border="#171923", menu_selected="#4f6fdc",
    menu_selected_text="#ffffff",
    video="#10121a", video_border="", video_text="#f3f5fb", video_muted="#9aa2b6",
    green="#23a55a", yellow="#f0b232", red="#da373c", red_hover="#a12828", idle="#7f879b",
    power_on="#248046", power_on_hover="#1a6334", link="#6cb6ff",
)

DEFAULT_THEME = "damasco"  # Apricot, the colors of the app icon
THEMES = {
    "damasco": {
        **_DARK,
        "name": "Apricot", "title_bar": "#20181C", "center": "#382B30", "sidebar": "#2C2227",
        "footer": "#241B20", "panel": "#2C2227", "dialog": "#2C2227", "inner": "#241B20",
        "inner_border": "#372A30", "virtual_border": "#554048", "text": "#F6E6E1", "strong": "#FFF4EC",
        "muted": "#CEB5B3", "card_text": "#F6E6E1", "card_strong": "#FFF4EC", "card_muted": "#CEB5B3",
        "field": "#1F181C", "field_text": "#FFF4EC", "field_muted": "#CEB5B3",
        "field_border": "#755660", "selected": "#FFA578", "selected_text": "#371B25",
        "item_hover": "#423037", "item_selected": "#57343E", "fold_text": "#CEB5B3",
        "fold_hover": "#FFF4EC", "primary": "#FFA578", "primary_hover": "#FFBC96",
        "primary_text": "#371B25", "primary_border": "#FFA578", "option": "#48343B",
        "option_hover": "#62444C", "option_text": "#FFF4EC", "round": "#2C2227",
        "round_hover": "#543840", "round_icon": "#FFE2CE", "round_selected": "#FFA578",
        "round_selected_icon": "#371B25", "round_disabled": "#382B30", "disabled": "#93777F",
        "hover": "#543840", "track": "#71515B", "fill": "#FFA578", "handle": "#FFF0DB",
        "switch_on": "#FFA578", "switch_on_knob": "#371B25", "virtual_on": "#FFA578",
        "switch_off": "#987F87", "divider": "#503B43", "scroll": "#77555E", "focus": "#FFC39D",
        "menu": "#23191D", "menu_text": "#FFF4EC", "menu_border": "#533943", "menu_selected": "#FFA578",
        "menu_selected_text": "#371B25", "video": "#171316", "video_text": "#FFF4EC",
        "video_muted": "#C9AFAC", "idle": "#AF9499", "power_on": "#267455", "power_on_hover": "#318460",
        "link": "#FFA578",
    },
    "dark": _DARK,
    "light": {
        **_DARK, "name": "Light", "dark": False,
        "title_bar": "#e3e5e8", "center": "#ffffff", "sidebar": "#f2f3f5", "footer": "#e3e5e8",
        "panel": "#f2f3f5", "dialog": "#ffffff",
        "inner": "#ffffff", "inner_border": "#d9dbdf", "virtual_border": "#d9dbdf",
        "text": "#2e3338", "strong": "#060607", "muted": "#5c5e66",
        "card_text": "#2e3338", "card_strong": "#060607", "card_muted": "#5c5e66", "error": "#c62a2f",
        "field": "#e3e5e8", "field_text": "#2e3338", "field_muted": "#5c5e66", "field_border": "#b5bac1",
        "item_hover": "#e6e8eb", "item_selected": "#d7d9dc", "item_selected_text": "#060607",
        "fold_text": "#5c5e66", "fold_hover": "#060607",
        "option": "#e3e5e8", "option_hover": "#d4d7dc", "option_text": "#2e3338",
        "round": "#e3e5e8", "round_hover": "#d4d7dc", "round_icon": "#2e3338",
        "round_selected": "#5865f2", "round_selected_icon": "#ffffff", "round_disabled": "#f2f3f5",
        "disabled": "#a5a9b1", "hover": "#dfe1e5",
        "track": "#c4c9d0", "handle_border": "#5865f2", "divider": "#dcdee2", "scroll": "#c4c9d0",
        "focus": "#0077c2", "menu": "#ffffff", "menu_text": "#2e3338", "menu_border": "#c4c9d0",
        "link": "#0067b0",
        "selected": "#5865f2",
        "primary": "#5865f2",
        "primary_hover": "#4752c4",
        "primary_border": "#5865f2",
        "fill": "#5865f2",
        "switch_off": "#80848e",
        "menu_selected": "#5865f2",
        "video": "#111214",
        "video_text": "#f2f3f5",
        "video_muted": "#949ba4",
        "idle": "#80848e",
    },
    "bibytuber": {
        **_DARK, "name": "BiByTuber", "cards": True, "grid": "#332e4e", "weight": 600, "bold": 800,
        "radius": 8, "outline": 3,
        "title_bar": "#344568", "center": "#211c3b", "sidebar": "#354159", "footer": "#2b3549",
        "panel": "#5a6f98", "dialog": "#d9cead", "card": "#d9cead", "card_border": "#344568",
        "inner": "#e6ddc2", "inner_border": "#344568", "virtual_border": "#344568",
        "text": "#e6ddc2", "strong": "#f3ecd6", "muted": "#b9c3d8",
        "card_text": "#344568", "card_strong": "#2a3856", "card_muted": "#4d5a78", "error": "#a3222b",
        "field": "#344568", "field_text": "#e6ddc2", "field_muted": "#d9cead", "field_border": "#344568",
        "selected": "#9db4e0", "selected_text": "#22304d",
        "item": "transparent", "item_hover": "#44537a", "item_selected": "#d9cead",
        "item_selected_text": "#344568",
        "fold": "#344568", "fold_text": "#e6ddc2", "fold_hover": "#ffffff",
        "primary": "#344568", "primary_hover": "#465b87", "primary_text": "#f3ecd6",
        "primary_border": "#d9cead",
        "option": "#344568", "option_hover": "#465b87", "option_text": "#f3ecd6",
        "round": "#344568", "round_hover": "#465b87", "round_icon": "#f3ecd6",
        "round_selected": "#9db4e0", "round_selected_icon": "#22304d", "round_disabled": "#c4b993",
        "disabled": "#968d70", "hover": "#c6ba95",
        "track": "#a89e7f", "fill": "#344568", "handle": "#f3ecd6", "handle_border": "#344568",
        "switch_off": "#8f876d", "divider": "#5b6883", "scroll": "#d9cead", "focus": "#c2571a",
        "menu": "#d9cead", "menu_text": "#344568", "menu_border": "#344568", "menu_selected": "#344568",
        "menu_selected_text": "#f3ecd6",
        "video": "#17132b", "video_border": "#d9cead", "video_text": "#f3ecd6", "video_muted": "#b9c3d8",
        "switch_on": "#2f8f57", "virtual_on": "#2f8f57",
        "green": "#2f8f57", "red": "#b8373f", "red_hover": "#93272e", "power_on": "#2f7d4d",
        "power_on_hover": "#24633c", "idle": "#9aa3b5", "link": "#cfe0ff",
    },
}

C = SimpleNamespace(**THEMES[DEFAULT_THEME])


def use(key):
    C.__dict__.update(THEMES.get(key, THEMES[DEFAULT_THEME]))


def stylesheet(font="Segoe UI"):
    line = f"{C.outline or 1}px solid"
    return f"""
QWidget {{ font-family: "Segoe UI", "{font}"; font-size: 14px; font-weight: {C.weight}; color: {C.text}; }}
QToolTip {{ background: {C.menu}; color: {C.menu_text}; border: 1px solid {C.menu_border}; padding: 6px 8px; }}
#root, #center {{ background: {C.center}; }}
#sidebar, #list {{ background: {C.sidebar}; }}
#panel, #content {{ background: {C.panel}; }}
#footer {{ background: {C.footer}; }}
#title {{ font-size: 16px; font-weight: {C.bold}; color: {C.strong}; }}
#section {{ font-size: 12px; font-weight: {max(C.bold, 700)}; color: {C.muted}; }}
#muted, #value {{ font-size: 12px; color: {C.muted}; }}
#error {{ font-size: 12px; color: {C.error}; }}
#divider {{ background: {C.divider}; border: none; }}

QDialog {{ background: {C.dialog}; }}
#sectionCard {{ background: {C.card}; border: none; border-radius: {C.radius + 2}px; }}
#strip {{ background: {C.card}; border-radius: {C.radius + 2}px; }}
QDialog QLabel, #sectionCard QLabel, #strip QLabel, #virtual QLabel {{ color: {C.card_text}; }}
QDialog #title, #virtual #title {{ color: {C.card_strong}; }}
QDialog #section, #sectionCard #section, QDialog #muted, #sectionCard #muted, #sectionCard #value, #strip #value,
#virtual #muted {{ color: {C.card_muted}; }}
QDialog #sidebar #section {{ color: {C.muted}; }}
QDialog #error, #sectionCard #error {{ color: {C.error}; }}
#videoTitle {{ font-size: 16px; font-weight: {C.bold}; color: {C.video_text}; }}
#videoMuted {{ font-size: 12px; color: {C.video_muted}; }}

#item {{ text-align: left; padding: 8px 10px; border: none; border-radius: {C.radius}px;
         background: {C.item}; color: {C.muted}; font-weight: {max(C.weight, 500)}; }}
#item:hover {{ background: {C.item_hover}; color: {C.text}; }}
#item:checked {{ background: {C.item_selected}; color: {C.item_selected_text}; }}
#segment {{ background: {C.field}; border: none; border-radius: {C.radius}px; padding: 7px 0;
            color: {C.field_muted}; }}
#segment:hover {{ color: {C.field_text}; }}
#segment:checked {{ background: {C.selected}; color: {C.selected_text}; font-weight: {C.bold}; }}
#segmentField {{ background: {C.field}; color: {C.field_text}; border: none; border-radius: {C.radius}px;
                 padding: 7px 4px; }}
#segmentField[used="true"] {{ background: {C.selected}; color: {C.selected_text}; font-weight: {C.bold};
                              selection-background-color: {C.selected_text}; selection-color: {C.selected}; }}
#segmentField:focus {{ border: 2px solid {C.focus}; padding: 5px 2px; }}
#item:focus, #segment:focus, #round:focus, #iconButton:focus, #primary:focus,
#effectFold:focus, #version:focus {{ border: 2px solid {C.focus}; }}
#round {{ background: {C.round}; border: none; border-radius: 24px; }}
#round:hover {{ background: {C.round_hover}; }}
#round:checked {{ background: {C.round_selected}; }}
#round:disabled {{ background: {C.round_disabled}; }}
#iconButton {{ background: transparent; border: none; border-radius: {C.radius}px; }}
#iconButton:hover {{ background: {C.hover}; }}
#sidebar #iconButton:hover {{ background: {C.option_hover}; }}
#capture {{ background: rgba(0, 0, 0, 150); border: 2px solid rgba(255, 255, 255, 190); border-radius: 24px; }}
#capture:hover {{ background: rgba(0, 0, 0, 215); border-color: #ffffff; }}
#capture:focus {{ border-color: {C.focus}; }}
#sourceButton {{ background: {C.field}; color: {C.field_text}; border: 1px solid {C.field};
                 border-radius: {C.radius}px; padding: 8px 12px; text-align: left; font-weight: {max(C.weight, 500)}; }}
#sourceButton:focus {{ border-color: {C.focus}; }}
#sourceList {{ background: {C.menu}; border: {line} {C.menu_border}; }}
#source {{ background: transparent; border: 2px solid transparent; border-radius: {C.radius}px; }}
#source:hover, #source:focus {{ border-color: {C.menu_selected}; }}
#source:checked {{ background: {C.menu_selected}; }}
#source:checked:focus {{ border-color: {C.focus}; }}
#overlay {{ background: rgba(0, 0, 0, 165); border: none; border-radius: 10px; }}
#overlayOption, #overlayAction {{ background: transparent; color: #e6e6e6; border: none; border-radius: 7px;
    padding: 5px 11px; font-size: 13px; }}
#overlayOption:hover {{ background: rgba(255, 255, 255, 40); }}
#overlayOption:checked {{ background: {C.selected}; color: {C.selected_text}; font-weight: 600; }}
#overlayAction {{ color: #ffffff; font-weight: 600; text-decoration: underline; }}
#overlayAction:hover {{ background: rgba(255, 255, 255, 40); }}
#overlayOption:focus, #overlayAction:focus {{ border: 2px solid {C.focus}; padding: 3px 9px; }}
#key {{ background: {C.field}; color: {C.field_text}; border: 1px solid {C.field_border};
    border-radius: {C.radius}px; padding: 7px 12px; font-weight: {C.bold}; }}
#key:hover {{ border-color: {C.focus}; }}
#key[empty="true"] {{ color: {C.field_muted}; font-weight: {C.weight}; }}
#key:focus, #key[listening="true"] {{ border: 2px solid {C.focus}; padding: 6px 11px; }}
#cardDivider {{ background: {C.track if C.cards else C.divider}; border: none; }}
#recording {{ background: rgba(0, 0, 0, 170); color: #ff8286; border-radius: 12px; padding: 4px 12px;
              font-weight: 600; }}
#message {{ background: rgba(0, 0, 0, 200); color: #ffffff; border: none; border-radius: 14px;
            padding: 7px 14px; }}
#message:hover {{ background: #000000; }}
#powerButton {{ background: {C.red}; border: none; border-radius: 24px; }}
#powerButton:hover {{ background: {C.red_hover}; }}
#powerButton[off="true"] {{ background: {C.power_on}; }}
#powerButton[off="true"]:hover {{ background: {C.power_on_hover}; }}

#primary {{ background: {C.primary}; color: {C.primary_text}; border: 2px solid {C.primary_border};
            border-radius: {C.radius}px; padding: 7px 16px; font-weight: {C.bold}; }}
#primary:hover {{ background: {C.primary_hover}; }}
#secondary {{ background: transparent; border: none; border-radius: {C.radius}px; padding: 9px 14px; }}
#secondary:hover {{ text-decoration: underline; }}
QDialog #secondary {{ color: {C.card_text}; }}
#danger {{ background: {C.red}; color: #ffffff; border: none; border-radius: {C.radius}px;
           padding: 9px 18px; font-weight: {C.bold}; }}
#danger:hover {{ background: {C.red_hover}; }}
#option, QColorDialog QPushButton, QMessageBox QPushButton {{ background: {C.option}; color: {C.option_text};
    border: none; border-radius: {C.radius}px; padding: 7px 14px; }}
#option:hover, QColorDialog QPushButton:hover, QMessageBox QPushButton:hover {{
    background: {C.option_hover}; }}
#option:focus {{ border: 2px solid {C.focus}; padding: 5px 12px; }}
#version {{ background: transparent; border: none; border-radius: 4px; padding: 4px 6px;
            font-size: 12px; color: {C.muted}; }}
#version:hover {{ color: {C.link}; text-decoration: underline; }}

#card {{ background: {C.inner}; border: {max(C.outline - 1, 1)}px solid {C.inner_border};
         border-radius: {C.radius + 2}px; }}
#folder {{ background: transparent; border: {max(C.outline - 1, 1)}px dashed {C.track};
           border-radius: {C.radius + 2}px; }}
#folder[target="true"] {{ border: 2px solid {C.focus}; }}
#dropLine {{ background: {C.focus}; border: none; border-radius: 1px; }}
#virtual {{ background: {C.card if C.cards else C.inner}; border: {line} {C.virtual_border};
            border-radius: 10px; }}
#virtual[active="true"] {{ border-color: {C.virtual_on}; }}
#tabs {{ background: {C.field}; border-radius: {C.radius + 4}px; }}
#tab {{ background: transparent; color: {C.field_muted}; border: none; border-radius: {C.radius}px; padding: 8px 4px; }}
#tab:hover {{ color: {C.field_text}; }}
#tab:checked {{ background: {C.selected}; color: {C.selected_text}; font-weight: {C.bold}; }}
#tab:focus {{ border: 2px solid {C.focus}; padding: 6px 2px; }}
#add {{ background: {C.option}; color: {C.option_text}; border: none; border-radius: {C.radius}px;
        padding: 9px 14px; font-weight: {C.bold}; }}
#add:hover {{ background: {C.option_hover}; }}
#add:focus {{ border: 2px solid {C.focus}; padding: 7px 12px; }}
#effectFold {{ text-align: left; background: transparent; border: none; border-radius: {C.radius}px;
               padding: 4px 0; font-weight: {C.bold}; color: {C.card_text}; }}
#effectFold:hover {{ color: {C.card_strong}; }}

QLineEdit, QSpinBox {{ background: {C.field}; color: {C.field_text}; border: 1px solid {C.field_border};
    border-radius: {C.radius}px; padding: 9px 10px; selection-background-color: {C.selected};
    selection-color: {C.selected_text}; }}
QSpinBox {{ padding: 3px 6px; }}
QLineEdit:focus {{ border-color: {C.focus}; }}
#code {{ background: {C.field}; color: {C.field_text}; border: 1px solid {C.field_border};
         border-radius: {C.radius}px; padding: 6px; font-family: "Consolas", "DejaVu Sans Mono", monospace;
         selection-background-color: {C.selected}; selection-color: {C.selected_text}; }}
#code:focus {{ border-color: {C.focus}; }}
QMenu {{ background: {C.menu}; border: {line} {C.menu_border}; padding: 6px; }}
QMenu::item {{ padding: 8px 26px 8px 14px; border-radius: 4px; color: {C.menu_text}; }}
QMenu::item:selected {{ background: {C.menu_selected}; color: {C.menu_selected_text}; }}
QMenu::item:disabled {{ color: {C.disabled}; background: transparent; }}
QMenu::separator {{ height: 1px; background: {C.divider}; margin: 4px 6px; }}
QComboBox {{ combobox-popup: 0; background: {C.field}; color: {C.field_text}; border: none;
             border-radius: {C.radius}px;
             padding: 8px 10px; }}
QComboBox:focus {{ border: 2px solid {C.focus}; padding: 6px 8px; }}
QComboBox::drop-down {{ border: none; width: 0; }}
QComboBox QAbstractItemView {{ background: {C.field}; color: {C.field_text}; outline: none;
    border: 1px solid {C.muted}; }}
QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 0 8px; border: none; }}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {{
    background: {C.selected}; color: {C.selected_text}; }}
QScrollArea {{ border: none; background: {C.panel}; }}
#settings, #settings #content {{ background: transparent; }}
#sidebar QScrollArea {{ background: {C.sidebar}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {C.scroll}; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; }}
QScrollBar::handle:horizontal {{ background: {C.scroll}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""
