# Appearance settings: the few theme values that can be changed in
# admin/appearance. static/css/theme.css holds the full set and the defaults;
# only values that differ are stored and written into the page.

import re as _theme_re

db.define_table('appearance',
    Field('setting', type='string', label='Setting', required=True, unique=True),
    Field('setting_value', type='string', label='Value'),
    format=lambda r: r.setting
)

# Must match :root in static/css/theme.css.
THEME_DEFAULTS = {'header': '#14233f', 'accent': '#f5b301', 'radius': 14}
THEME_RADIUS_MAX = 24
_THEME_DARK_INK = '#14213a'


def theme_clean(setting, value):
    """The value if it is safe to write into CSS, else None."""
    if setting == 'radius':
        try:
            return max(0, min(THEME_RADIUS_MAX, int(value)))
        except (ValueError, TypeError):
            return None
    if setting in THEME_DEFAULTS and _theme_re.fullmatch(r'#[0-9a-fA-F]{6}', value or ''):
        return value.lower()
    return None


def theme_settings():
    """Current values: saved ones over the defaults."""
    values = dict(THEME_DEFAULTS)
    for row in db(db.appearance).select():
        value = theme_clean(row.setting, row.setting_value)
        if value is not None:
            values[row.setting] = value
    return values


def _theme_rgb(colour):
    return [int(colour[i:i + 2], 16) for i in (1, 3, 5)]


def theme_ink(colour):
    """Dark or white text, whichever contrasts more with the colour (WCAG)."""
    def lum(c):
        parts = [v / 255 for v in _theme_rgb(c)]
        parts = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in parts]
        return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]
    bg = lum(colour)
    on_dark_ink = (bg + .05) / (lum(_THEME_DARK_INK) + .05)
    on_white = 1.05 / (bg + .05)
    return _THEME_DARK_INK if on_dark_ink >= on_white else '#ffffff'


def theme_css():
    """:root overrides for the layouts; empty when everything is default."""
    values = theme_settings()
    css = []
    if values['header'] != THEME_DEFAULTS['header']:
        css += ['--th-header:' + values['header'], '--th-header-ink:' + theme_ink(values['header'])]
    if values['accent'] != THEME_DEFAULTS['accent']:
        soft = '#' + ''.join('%02x' % round(v * .2 + 255 * .8) for v in _theme_rgb(values['accent']))
        css += ['--th-accent:' + values['accent'], '--th-accent-ink:' + theme_ink(values['accent']),
                '--th-accent-soft:' + soft]
    if values['radius'] != THEME_DEFAULTS['radius']:
        css.append('--th-radius:%dpx' % values['radius'])
    return XML('<style>:root{%s}</style>' % ';'.join(css)) if css else ''
