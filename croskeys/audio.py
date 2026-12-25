# -*- coding: utf-8 -*-
"""System volume via Windows Core Audio (pycaw).

The engine talks to audio from two worker threads (the EC runner refreshes the
state, the fast worker applies volume keys), so COM is initialised and the
endpoint interface cached per thread instead of per object.
"""
import threading

import comtypes
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

_local = threading.local()


def _com_ready():
    """CoInitialize once per thread."""
    if not getattr(_local, "com", False):
        try:
            comtypes.CoInitialize()
        except Exception:  # noqa: BLE001
            pass
        _local.com = True


def _endpoint_volume(dev):
    """Works with both pycaw APIs: AudioDevice(.EndpointVolume) and raw IMMDevice."""
    if hasattr(dev, "EndpointVolume"):
        return dev.EndpointVolume
    iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return iface.QueryInterface(IAudioEndpointVolume)


class Audio:
    def _iface(self):
        v = getattr(_local, "speaker", None)
        if v is None:
            _com_ready()
            v = _endpoint_volume(AudioUtilities.GetSpeakers())
            _local.speaker = v
        return v

    def get(self):
        """-> (percent 0-100, muted bool)"""
        try:
            v = self._iface()
            return int(round(v.GetMasterVolumeLevelScalar() * 100)), bool(v.GetMute())
        except Exception:  # noqa: BLE001
            _local.speaker = None
            return None, False

    def set(self, pct):
        pct = max(0, min(100, int(round(pct))))
        try:
            self._iface().SetMasterVolumeLevelScalar(pct / 100.0, None)
            return True
        except Exception:  # noqa: BLE001
            _local.speaker = None
            return False

    def get_mute(self):
        try:
            return bool(self._iface().GetMute())
        except Exception:  # noqa: BLE001
            _local.speaker = None
            return False

    def set_mute(self, muted):
        try:
            self._iface().SetMute(bool(muted), None)
            return True
        except Exception:  # noqa: BLE001
            _local.speaker = None
            return False

    def toggle_mute(self):
        try:
            v = self._iface()
            v.SetMute(not bool(v.GetMute()), None)
            return True
        except Exception:  # noqa: BLE001
            _local.speaker = None
            return False


class Mic:
    """Default recording device mute (IAudioEndpointVolume on the capture endpoint)."""

    def _iface(self):
        v = getattr(_local, "mic", None)
        if v is None:
            _com_ready()
            v = _endpoint_volume(AudioUtilities.GetMicrophone())
            _local.mic = v
        return v

    def get_mute(self):
        try:
            return bool(self._iface().GetMute())
        except Exception:  # noqa: BLE001
            _local.mic = None
            return False

    def toggle(self):
        try:
            v = self._iface()
            v.SetMute(not bool(v.GetMute()), None)
            return True
        except Exception:  # noqa: BLE001
            _local.mic = None
            return False
