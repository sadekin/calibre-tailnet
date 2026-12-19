from calibre.customize import InterfaceActionBase


class CalibreTailnet(InterfaceActionBase):
    name = 'Calibre Tailnet'
    description = 'Private read-only access to your library through Tailscale'
    supported_platforms = ['osx']
    author = 'sadekin'
    version = (0, 1, 1)
    minimum_calibre_version = (7, 0, 0)
    actual_plugin = 'calibre_plugins.calibre_tailnet.ui:TailnetAction'
