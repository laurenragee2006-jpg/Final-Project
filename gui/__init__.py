"""
gui package — the CustomTkinter user interface.

    app_window.py    main window, sidebar navigation, global error safety net
    theme.py         colors, fonts, spacing, table styling
    brand_assets.py  Pillow-drawn SwollenHippo logo
    widgets.py       reusable labeled fields, tables, badges, banners, dialogs
    views/           one module per screen

GUI code never contains SQL; it calls the services in logic/.
"""
