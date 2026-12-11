# dmgbuild settings for the MultiConverter disk image.
#   dmgbuild -s installer/dmg_settings.py -D app=path/MultiConverter.app -D artwork=installer/artwork \
#            MultiConverter MultiConverter.dmg
# `defines` is provided by dmgbuild. Icon positions match installer/make_artwork.py.
import os.path

application = defines["app"]  # noqa: F821
artwork = defines["artwork"]  # noqa: F821
appname = os.path.basename(application)

format = "UDZO"
compression_level = 9
filesystem = "HFS+"
files = [application]
symlinks = {"Applications": "/Applications"}
icon_locations = {appname: (170, 205), "Applications": (470, 205)}

# dmgbuild picks up dmg-background@2x.png automatically for Retina screens.
background = os.path.join(artwork, "dmg-background.png")
window_rect = ((200, 120), (640, 400))
default_view = "icon-view"
show_status_bar = False
show_tab_view = False
show_toolbar = False
show_pathbar = False
show_sidebar = False
icon_size = 112
text_size = 13
label_pos = "bottom"
arrange_by = None
