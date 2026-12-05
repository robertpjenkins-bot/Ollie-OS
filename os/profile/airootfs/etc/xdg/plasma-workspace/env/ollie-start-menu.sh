# Ollie OS (run by KDE at each login, before the desktop starts): the panel's
# start menu is Ollie OS's copy of KDE's, with Recovery Mode next to Shut Down,
# while it is in place for this KDE (/usr/local/lib/ollie/start-menu), and
# KDE's own otherwise. The start menu's settings and favorites stay the same.
ollie_panel="${XDG_CONFIG_HOME:-$HOME/.config}/plasma-org.kde.plasma.desktop-appletsrc"
if [ -f "$ollie_panel" ]; then
    if [ -f /usr/share/plasma/plasmoids/org.ollieos.kickoff/metadata.json ]; then
        sed -i 's/^plugin=org\.kde\.plasma\.kickoff$/plugin=org.ollieos.kickoff/' "$ollie_panel"
    else
        sed -i 's/^plugin=org\.ollieos\.kickoff$/plugin=org.kde.plasma.kickoff/' "$ollie_panel"
    fi
fi
unset ollie_panel
