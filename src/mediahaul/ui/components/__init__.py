"""The window's sections. Each owns its widgets and exposes methods and callbacks; none holds app state."""

from . import dialog
from .composer import Composer
from .download_row import DownloadRow
from .downloads_panel import DownloadsPanel
from .header import Header
from .media_preview import MediaPreview
from .playlist_picker import PlaylistPicker

__all__ = ["dialog", "Composer", "DownloadRow", "DownloadsPanel", "Header", "MediaPreview", "PlaylistPicker"]
