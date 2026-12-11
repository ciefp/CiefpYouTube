# -*- coding: utf-8 -*-
from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList
from Components.ProgressBar import ProgressBar
from Components.Pixmap import Pixmap
from Tools.LoadPixmap import LoadPixmap
from Screens.ChoiceBox import ChoiceBox
from enigma import eServiceReference, eTimer
from enigma import ePicLoad
import subprocess
import datetime
import os
import time
import threading
import json
from Components.config import ConfigSelection, getConfigListEntry
import urllib.request
import hashlib

SETTINGS_FILE = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/settings.json"
BROKEN_LINKS_LOG = "/tmp/ciefp_youtube_broken_links.log"
YT_CACHE_FILE = "/tmp/ciefp_yt_cache.json"
CACHE_TTL = 5 * 3600
THUMB_CACHE_DIR = "/tmp/ciefp_thumbs/"


def _load_cache():
    try:
        if os.path.exists(YT_CACHE_FILE):
            with open(YT_CACHE_FILE, 'r') as f:
                return json.load(f)
    except:
        pass
    return {}


def _save_cache(cache):
    try:
        with open(YT_CACHE_FILE, 'w') as f:
            json.dump(cache, f)
    except:
        pass


def _extract_video_id(url):
    """Izvlači YouTube video ID iz URL-a."""
    import re
    m = re.search(r'(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})', url)
    return m.group(1) if m else url


def get_cached_url(url):
    """Vraća keširani direktni URL ako postoji i nije istekao."""
    cache = _load_cache()
    vid = _extract_video_id(url)
    entry = cache.get(vid)
    if entry:
        ts, direct = entry
        if time.time() - ts < CACHE_TTL:
            return direct
    return None


def set_cached_url(url, direct):
    cache = _load_cache()
    vid = _extract_video_id(url)
    cache[vid] = (time.time(), direct)
    now = time.time()
    cache = {k: v for k, v in cache.items() if now - v[0] < CACHE_TTL}
    _save_cache(cache)


def get_mini_skin_opacity():
    settings_file = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/settings.json"
    opacity_map = {
        '100': 'FF', '90': 'E6', '80': 'CC', '70': 'B3',
        '60': '99', '50': '80', '40': '66', '30': '4D',
        '20': '33', '10': '1A', '0': '00',
    }
    try:
        if os.path.exists(settings_file):
            with open(settings_file, 'r') as f:
                data = json.load(f)
                opacity = data.get('mini_skin_opacity', '50')
                return opacity_map.get(str(opacity), '80')
    except:
        pass
    return '80'


def load_quality_setting():
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, 'r') as f:
                data = json.load(f)
                return data.get('quality', '720')
    except:
        pass
    return '720'


def get_video_format(quality):
    """Vraća format za yt-dlp koji daje JEDAN link (video+audio zajedno)."""
    if quality == "2160":
        return 'best[height<=2160][ext=mp4]/best[ext=mp4]/best'
    elif quality == "1080":
        return 'best[height<=1080][ext=mp4]/best[ext=mp4]/best'
    elif quality == "720":
        return 'best[height<=720][ext=mp4]/best[ext=mp4]/best'
    else:
        return 'best[ext=mp4]/best'


def get_player_type():
    settings_file = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/settings.json"
    try:
        if os.path.exists(settings_file):
            with open(settings_file, 'r') as f:
                data = json.load(f)
                return data.get('player_type', '4097')
    except:
        pass
    return '4097'


def get_webcam_timeout():
    settings_file = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/settings.json"
    try:
        if os.path.exists(settings_file):
            with open(settings_file, 'r') as f:
                data = json.load(f)
                return int(data.get('webcam_timeout', '20'))
    except:
        pass
    return 20


def log_broken_link(url, title, error_msg=""):
    try:
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(BROKEN_LINKS_LOG, 'a') as f:
            f.write(f"\n{'─'*80}\n")
            f.write(f"📅 [{timestamp}]\n")
            f.write(f"📺 TITLE: {title}\n")
            f.write(f"🔗 URL: {url}\n")
            if error_msg:
                f.write(f"⚠️ ERROR: {error_msg}\n")
            f.write(f"{'─'*80}\n")
    except:
        pass

def download_thumbnail(url, video_id):
    """Preuzima sličicu na lokalni disk i vraća putanju."""
    if not url and not video_id:
        return None

    try:
        if not os.path.exists(THUMB_CACHE_DIR):
            os.makedirs(THUMB_CACHE_DIR)

        # Napravi sigurno ime fajla
        filename = hashlib.md5(video_id.encode()).hexdigest() + ".jpg"
        filepath = os.path.join(THUMB_CACHE_DIR, filename)

        # Ako već postoji, ne skidaj ponovo
        if os.path.exists(filepath):
            # Proveri da li je fajl ispravan JPEG (ne WebP)
            try:
                with open(filepath, 'rb') as f:
                    header = f.read(4)
                if header[:2] != b'\xff\xd8':  # JPEG header
                    os.remove(filepath)
                else:
                    return filepath
            except:
                pass

        # Forsiraj JPEG format koristeći video ID
        # video_id je zapravo URL, pa izvuci YouTube ID
        import re
        m = re.search(r'(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})', video_id)
        if m:
            yt_id = m.group(1)
            # Koristi hqdefault.jpg koji je uvek JPEG
            jpeg_url = f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg"
        else:
            jpeg_url = url

        # Preuzmi
        req = urllib.request.Request(jpeg_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = response.read()

        # Proveri da li je JPEG
        if data[:2] != b'\xff\xd8':
            print(f"[CiefpYouTube] Downloaded file is not JPEG, skipping: {video_id[:20]}")
            return None

        with open(filepath, 'wb') as f:
            f.write(data)

        return filepath
    except Exception as e:
        print(f"[CiefpYouTube] Thumb download failed: {e}")
        return None

def extract_with_ytdlp(url):
    """
    Ekstrahuje direktni stream URL koristeći yt-dlp subprocess.
    Forsira node kao JS runtime.
    Vraća (direct_url, error_msg).
    """
    quality = load_quality_setting()
    video_format = get_video_format(quality)

    try:
        cmd = [
            'yt-dlp',
            '-g',
            '-f', video_format,
            '--no-warnings',
            '--no-check-formats',
            '--js-runtimes', 'node',
            url
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)

        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().split('\n')[0], None

        # Fallback 1: best bez restrikcija
        cmd2 = [
            'yt-dlp', '-g', '-f', 'best',
            '--no-warnings', '--no-check-formats',
            '--js-runtimes', 'node', url
        ]
        r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=90)
        if r2.returncode == 0 and r2.stdout.strip():
            return r2.stdout.strip().split('\n')[0], None

        err = (r2.stderr or result.stderr or "unknown")[:200]
        return None, err

    except subprocess.TimeoutExpired:
        return None, "timeout (>90s)"
    except Exception as e:
        return None, str(e)[:200]

def extract_hls_url(url, quality="720"):
    """
    Ekstrahuje HLS manifest URL preko yt-dlp -g.
    Vraća (hls_url, error_msg).
    HLS (.m3u8) rade i u exteplayer3 i u GStreamer-u.
    """
    if quality == "2160":
        fmt = "best[height<=2160][ext=mp4]/best[height<=2160]/best"
    elif quality == "1080":
        fmt = "best[height<=1080][ext=mp4]/best[height<=1080]/best"
    elif quality == "720":
        fmt = "best[height<=720][ext=mp4]/best[height<=720]/best"
    else:
        fmt = "best[height<=480]/best"

    cookies_path = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/cookies.txt"

    attempts = []
    if os.path.exists(cookies_path):
        attempts.append([
            'yt-dlp', '-g', '-f', fmt,
            '--extractor-args', 'youtube:skip=dash',
            '--cookies', cookies_path,
            '--no-warnings', '--no-check-formats',
            '--js-runtimes', 'node', url
        ])

    attempts.append([
        'yt-dlp', '-g', '-f', fmt,
        '--extractor-args', 'youtube:skip=dash;player_client=tv_embedded,web_embedded',
        '--no-warnings', '--no-check-formats',
        '--js-runtimes', 'node', url
    ])

    attempts.append([
        'yt-dlp', '-g', '-f', fmt,
        '--extractor-args', 'youtube:skip=dash;player_client=android',
        '--no-warnings', '--no-check-formats',
        '--js-runtimes', 'node', url
    ])

    last_err = None
    for cmd in attempts:
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if result.returncode == 0 and result.stdout.strip():
                lines = [u.strip() for u in result.stdout.strip().split('\n') if u.strip().startswith('http')]
                if lines:
                    return lines[0], None
            last_err = (result.stderr or "empty output")[:200]
        except subprocess.TimeoutExpired:
            last_err = "timeout (>60s)"
        except Exception as e:
            last_err = str(e)[:200]

    return None, last_err


def extract_direct_url(url, quality="720"):
    """
    Ekstrahuje DIREKTNI MP4 URL (video+audio u jednom fajlu).
    Ovo radi u SVIM plejerima (GStreamer i Exteplayer3) bez potrebe za .mpd fajlom.
    """
    if quality == "2160":
        fmt = "best[height<=2160][ext=mp4]/best[ext=mp4]/best"
    elif quality == "1080":
        fmt = "best[height<=1080][ext=mp4]/best[ext=mp4]/best"
    elif quality == "720":
        fmt = "best[height<=720][ext=mp4]/best[ext=mp4]/best"
    else:
        fmt = "best[ext=mp4]/best"

    cmd = [
        'yt-dlp', '-g', '-f', fmt,
        '--no-warnings', '--no-check-formats',
        '--js-runtimes', 'node',
        url
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode == 0 and result.stdout.strip():
            # yt-dlp vraća SAMO JEDAN URL za single-stream format
            return result.stdout.strip().split('\n')[0], None
        return None, result.stderr[:200]
    except Exception as e:
        return None, str(e)[:200]

def create_mpd_file(video_url, audio_url, video_title=None, output_dir=None):
    """
    Pravi MPEG-DASH .mpd fajl koji GStreamer može da pušti.
    Ako je audio_url None, koristi single-stream (video već ima audio).
    """
    import uuid
    import re
    if not output_dir:
        output_dir = "/tmp"

    try:
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
    except:
        output_dir = "/tmp"

    if video_title:
        safe = re.sub(r'[^\w\s-]', '', video_title)[:60].strip()
        safe = re.sub(r'\s+', '_', safe)
        if not safe:
            safe = uuid.uuid4().hex[:8]
        output_path = os.path.join(output_dir, f"{safe}.mpd")
    else:
        output_path = os.path.join(output_dir, f"ciefp_yt_{uuid.uuid4().hex[:8]}.mpd")

    if audio_url:
        mpd_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<MPD xmlns="urn:mpeg:dash:schema:mpd:2011"
     type="static"
     minBufferTime="PT2S"
     profiles="urn:mpeg:dash:profile:isoff-on-demand:2011">
  <Period id="0" start="PT0S">
    <AdaptationSet id="0" contentType="video" mimeType="video/mp4" segmentAlignment="true" startWithSAP="1">
      <Representation id="0" bandwidth="2000000" codecs="avc1.4d401f" width="1280" height="720">
        <BaseURL>{video_url}</BaseURL>
        <SegmentBase indexRange="0-0">
          <Initialization range="0-0"/>
        </SegmentBase>
      </Representation>
    </AdaptationSet>
    <AdaptationSet id="1" contentType="audio" mimeType="audio/mp4" segmentAlignment="true" startWithSAP="1">
      <Representation id="1" bandwidth="128000" codecs="mp4a.40.2">
        <BaseURL>{audio_url}</BaseURL>
        <SegmentBase indexRange="0-0">
          <Initialization range="0-0"/>
        </SegmentBase>
      </Representation>
    </AdaptationSet>
  </Period>
</MPD>'''
    else:
        mpd_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<MPD xmlns="urn:mpeg:dash:schema:mpd:2011"
     type="static"
     minBufferTime="PT2S"
     profiles="urn:mpeg:dash:profile:isoff-on-demand:2011">
  <Period id="0" start="PT0S">
    <AdaptationSet id="0" contentType="video" mimeType="video/mp4" segmentAlignment="true" startWithSAP="1">
      <Representation id="0" bandwidth="1000000" codecs="avc1.4d401f" width="1280" height="720">
        <BaseURL>{video_url}</BaseURL>
        <SegmentBase indexRange="0-0">
          <Initialization range="0-0"/>
        </SegmentBase>
      </Representation>
    </AdaptationSet>
  </Period>
</MPD>'''

    try:
        with open(output_path, 'w') as f:
            f.write(mpd_content)
        return output_path
    except Exception as e:
        print(f"[CiefpYouTube] Error writing MPD: {e}")
        return None

def play_mpd_file(session, mpd_path, title):
    """Pusti .mpd fajl preko GStreamer-a (4097). Exteplayer3 ne podržava MPD."""
    try:
        # UVEK 4097 za MPD - exteplayer3 ne može da pušti MPD manifest
        ref = eServiceReference(4097, 0, mpd_path)
        ref.setName(title)
        session.nav.playService(ref)
        print(f"[CiefpYouTube] Playing MPD via GStreamer (4097): {mpd_path}")
        return True
    except Exception as e:
        print(f"[CiefpYouTube] Error playing MPD: {e}")
        return False

def get_cache_path():
    """Vraća cache path iz settings."""
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, 'r') as f:
                data = json.load(f)
                return data.get('cache_path', '/tmp/')
    except:
        pass
    return '/tmp/'

# ============================================================
# CACHE MANAGER (singleton) - za auto-delete skinutih fajlova
# ============================================================
class CacheManager:
    """Prati reprodukciju skinutih fajlova i briše ih po završetku (ako je auto-delete).
    Singleton - jedna instanca za celu aplikaciju."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(CacheManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.monitored_files = {}  # filepath -> {session, timer, last_position, stuck_count}

    def start_monitoring(self, filepath, session):
        """Počni da pratiš fajl - obriši ga kad reprodukcija završi."""
        if not filepath or not os.path.exists(filepath):
            print(f"[CacheManager] File not found: {filepath}")
            return

        print(f"[CacheManager] Monitoring: {filepath}")

        timer = eTimer()
        timer.callback.append(lambda: self._check_playback(filepath))

        self.monitored_files[filepath] = {
            'session': session,
            'timer': timer,
            'last_position': -1,
            'stuck_count': 0,
            'check_count': 0
        }

        timer.start(5000)  # svakih 5 sekundi

    def _check_playback(self, filepath):
        """Proveri da li je reprodukcija završena."""
        info = self.monitored_files.get(filepath)
        if not info:
            return

        session = info['session']
        info['check_count'] += 1

        try:
            service = session.nav.getCurrentService()

            if not service:
                info['stuck_count'] += 1
                # 2 provere bez servisa = reprodukcija završena
                if info['stuck_count'] >= 2:
                    self._handle_end(filepath)
                return

            seek = service.seek()
            if seek:
                position = seek.getPlayPosition()
                length = seek.getLength()

                if position and length:
                    try:
                        pos_secs = int(position[1] / 90000)
                        len_secs = int(length[1] / 90000)

                        # Ako je na kraju (u zadnjih 5s) - završeno
                        if len_secs > 0 and pos_secs >= len_secs - 5:
                            self._handle_end(filepath)
                            return

                        # Detekcija "stuck"
                        if pos_secs == info['last_position']:
                            info['stuck_count'] += 1
                            if info['stuck_count'] >= 6:  # 30s bez napretka
                                self._handle_end(filepath)
                                return
                        else:
                            info['stuck_count'] = 0

                        info['last_position'] = pos_secs
                    except:
                        pass

        except Exception as e:
            print(f"[CacheManager] Monitor error: {e}")

    def _handle_end(self, filepath):
        """Reprodukcija završena - odluči šta sa fajlom."""
        info = self.monitored_files.pop(filepath, None)
        if info and info['timer']:
            try:
                info['timer'].stop()
            except:
                pass

        # Proveri auto-delete opciju
        try:
            with open(SETTINGS_FILE, 'r') as f:
                data = json.load(f)
                auto_delete = data.get('auto_delete_cache', 'yes')
        except:
            auto_delete = 'yes'

        if auto_delete == 'yes':
            self._delete_file(filepath)
        elif auto_delete == 'ask':
            session = info['session'] if info else None
            if session:
                from Screens.MessageBox import MessageBox
                session.openWithCallback(
                    lambda ans: self._do_delete(ans, filepath),
                    MessageBox,
                    f"Delete downloaded file?\n\n{os.path.basename(filepath)}",
                    MessageBox.TYPE_YESNO
                )
        # 'no' - ostavi fajl

    def _delete_file(self, filepath):
        """Obriši fajl."""
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
                print(f"[CacheManager] Deleted: {filepath}")
        except Exception as e:
            print(f"[CacheManager] Error deleting: {e}")

    def _do_delete(self, answer, filepath):
        if answer:
            self._delete_file(filepath)


# ============================================================
# CIEFP SHORTS PLAYER - GRID 2x3 sa opisom ispod slika
# ============================================================
class CiefpShortsPlayer(Screen):
    skin = """
        <screen position="center,center" size="1920,1080" title="CiefpYouTube Player" backgroundColor="#660033" flags="wfNoBorder">
            <!-- Header -->
            <eLabel position="0,0" size="1920,100" backgroundColor="#1a1a1a" zPosition="-1" />
            <widget name="playlist_title" position="60,25" size="1500,50" font="Regular;40" foregroundColor="#ffffff" backgroundColor="#1a1a1a" transparent="1" />

            <!-- Status (Page X of Y) u zaglavlju desno -->
            <widget name="page_label" position="1600,25" size="260,50" font="Regular;30" halign="right" foregroundColor="#ffcc00" backgroundColor="#1a1a1a" transparent="1" />

            <!-- GRID (2 reda x 3 kolone) - Slike su 580x326 -->
            <!-- Prvi red -->
            <widget name="pix_0" position="30,130" size="580,326" alphatest="blend" />
            <widget name="pix_1" position="650,130" size="580,326" alphatest="blend" />
            <widget name="pix_2" position="1270,130" size="580,326" alphatest="blend" />

            <widget name="title_0" position="30,460" size="580,60" font="Regular;22" halign="left" foregroundColor="#ffffff" backgroundColor="#660033" transparent="1" />
            <widget name="title_1" position="650,460" size="580,60" font="Regular;22" halign="left" foregroundColor="#ffffff" backgroundColor="#660033" transparent="1" />
            <widget name="title_2" position="1270,460" size="580,60" font="Regular;22" halign="left" foregroundColor="#ffffff" backgroundColor="#660033" transparent="1" />

            <widget name="info_0" position="30,520" size="580,40" font="Regular;24" halign="center" foregroundColor="#ffcc00" backgroundColor="#660033" transparent="1" />
            <widget name="info_1" position="650,520" size="580,40" font="Regular;24" halign="center" foregroundColor="#ffcc00" backgroundColor="#660033" transparent="1" />
            <widget name="info_2" position="1270,520" size="580,40" font="Regular;24" halign="center" foregroundColor="#ffcc00" backgroundColor="#660033" transparent="1" />

            <!-- Drugi red -->
            <widget name="pix_3" position="30,590" size="580,326" alphatest="blend" />
            <widget name="pix_4" position="650,590" size="580,326" alphatest="blend" />
            <widget name="pix_5" position="1270,590" size="580,326" alphatest="blend" />

            <widget name="title_3" position="30,920" size="580,60" font="Regular;22" halign="left" foregroundColor="#ffffff" backgroundColor="#660033" transparent="1" />
            <widget name="title_4" position="650,920" size="580,60" font="Regular;22" halign="left" foregroundColor="#ffffff" backgroundColor="#660033" transparent="1" />
            <widget name="title_5" position="1270,920" size="580,60" font="Regular;22" halign="left" foregroundColor="#ffffff" backgroundColor="#660033" transparent="1" />

            <widget name="info_3" position="30,980" size="580,40" font="Regular;24" halign="center" foregroundColor="#ffcc00" backgroundColor="#660033" transparent="1" />
            <widget name="info_4" position="650,980" size="580,40" font="Regular;24" halign="center" foregroundColor="#ffcc00" backgroundColor="#660033" transparent="1" />
            <widget name="info_5" position="1270,980" size="580,40" font="Regular;24" halign="center" foregroundColor="#ffcc00" backgroundColor="#660033" transparent="1" />

            <!-- Frame za selekciju (mora biti iznad slika, zato zPosition 10) -->
            <widget name="selection_frame" position="30,130" size="580,326" zPosition="10" alphatest="on" />

            <!-- Footer -->
            <widget name="status" position="60,1030" size="1800,30" font="Regular;24" foregroundColor="#ffcc00" backgroundColor="#660033" transparent="1" />
        </screen>
    """

    def __init__(self, session, playlist, webcam_mode=False, bouquet_version="", playlist_title=""):
        Screen.__init__(self, session)
        self.session = session
        self.playlist = playlist
        self.index = 0
        self.playlist_title = playlist_title

        # Grid postavke
        self.grid_columns = 3
        self.grid_rows = 2
        self.grid_page_size = self.grid_columns * self.grid_rows
        self.grid_index = 0

        # Postavi dinamički naslov
        if self.playlist_title:
            display_title = f"..:: {self.playlist_title} ::.."
        else:
            display_title = "..:: CiefpYouTube Browser ::.."

        self["playlist_title"] = Label(display_title)
        self["status"] = Label("Arrows Navigate | OK Options | EXIT Back")
        self["page_label"] = Label("")

        # Inicijalizacija grid widgeta
        self.grid_pixmaps = []
        self.grid_titles = []
        self.grid_infos = []

        for i in range(self.grid_page_size):
            self[f"pix_{i}"] = Pixmap()
            self[f"title_{i}"] = Label("")
            self[f"info_{i}"] = Label("")
            self.grid_pixmaps.append(self[f"pix_{i}"])
            self.grid_titles.append(self[f"title_{i}"])
            self.grid_infos.append(self[f"info_{i}"])

        self["selection_frame"] = Pixmap()

        # Actions
        self["actions"] = ActionMap(["SetupActions", "DirectionActions"], {
            "cancel": self.close,
            "ok": self.okClicked,
            "up": self.moveUp,
            "down": self.moveDown,
            "left": self.moveLeft,
            "right": self.moveRight,
        }, -1)

        self.onLayoutFinish.append(self.load_frame)
        self.onLayoutFinish.append(self.render_grid)
        # Pokreni učitavanje slika u pozadini
        threading.Thread(target=self._load_thumbnails_bg, daemon=True).start()

    def load_frame(self):
        """Učitava frame.png iz CiefpYouTube foldera."""
        frame_path = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/frame.png"

        if os.path.exists(frame_path):
            frame_pixmap = LoadPixmap(frame_path)
            if frame_pixmap and self["selection_frame"].instance:
                self["selection_frame"].instance.setPixmap(frame_pixmap)
                self["selection_frame"].show()
        else:
            print(f"[CiefpYouTube] frame.png not found at: {frame_path}")

    def render_grid(self):
        """Prikazuje trenutnu stranicu sa 6 videa."""
        if not self.playlist:
            return

        page = self.grid_index // self.grid_page_size
        start = page * self.grid_page_size
        end = min(start + self.grid_page_size, len(self.playlist))

        # Prikaz stranice
        total_pages = (len(self.playlist) + self.grid_page_size - 1) // self.grid_page_size
        self["page_label"].setText(f"Page {page + 1} of {total_pages}")

        for slot in range(self.grid_page_size):
            idx = start + slot
            if idx < end:
                video = self.playlist[idx]
                title = video.get('title', 'Unknown Video')
                author = video.get('author', 'Unknown')
                duration = video.get('duration', '')

                # Postavi tekst ispod slike
                self.grid_titles[slot].setText(title[:60] + "..." if len(title) > 60 else title)
                self.grid_infos[slot].setText(f"{author} | {duration}")

                # Postavi thumbnail direktno iz keša ako postoji (da ne čekamo učitavanje)
                thumb_url = video.get('thumbnail', '')
                if thumb_url:
                    video_id = video.get('url', str(idx))
                    local_path = download_thumbnail(thumb_url, video_id)  # Vraća keširani fajl ako postoji
                    if local_path and os.path.exists(local_path):
                        pixmap = LoadPixmap(local_path)
                        if pixmap and self.grid_pixmaps[slot].instance:
                            self.grid_pixmaps[slot].instance.setPixmap(pixmap)
                    else:
                        # Ako nema keša, očisti sliku da se ne vidi stara
                        if self.grid_pixmaps[slot].instance:
                            self.grid_pixmaps[slot].instance.setPixmap(None)
            else:
                # Očisti slotove koji nemaju video
                self.grid_titles[slot].setText("")
                self.grid_infos[slot].setText("")
                if self.grid_pixmaps[slot].instance:
                    self.grid_pixmaps[slot].instance.setPixmap(None)

        self.update_selector()

    def update_selector(self):
        """Pomera frame na trenutno selektovanu sliku."""
        slot = self.grid_index % self.grid_page_size
        row = slot // self.grid_columns
        col = slot % self.grid_columns

        # Koordinate na osnovu skin-a (X: 30 + col*620, Y: 130 + row*460)
        x = 30 + (col * 620)
        y = 130 + (row * 460)

        if self["selection_frame"].instance:
            from enigma import ePoint
            self["selection_frame"].instance.move(ePoint(x, y))

    def moveUp(self):
        if self.grid_index - self.grid_columns >= 0:
            self.grid_index -= self.grid_columns
            self.render_grid()

    def moveDown(self):
        if self.grid_index + self.grid_columns < len(self.playlist):
            self.grid_index += self.grid_columns
            self.render_grid()

    def moveLeft(self):
        if self.grid_index > 0:
            self.grid_index -= 1
            self.render_grid()

    def moveRight(self):
        if self.grid_index < len(self.playlist) - 1:
            self.grid_index += 1
            self.render_grid()

    def _load_thumbnails_bg(self):
        """Učitava slike u pozadini i postavlja ih na ekran."""
        from twisted.internet import reactor

        for i, video in enumerate(self.playlist):
            thumb_url = video.get('thumbnail', '')
            if not thumb_url:
                continue

            video_id = video.get('url', str(i))
            local_path = download_thumbnail(thumb_url, video_id)
            if not local_path:
                continue

            try:
                pixmap = LoadPixmap(local_path)
                if pixmap:
                    reactor.callFromThread(self._update_thumb, i, pixmap)
            except Exception as e:
                print(f"[CiefpYouTube] LoadPixmap error: {e}")

    def _update_thumb(self, index, pixmap):
        """Ažurira sliku u gridu nakon učitavanja (samo ako je na trenutnoj stranici)."""
        try:
            # Proveravamo da li indeks pripada trenutno prikazanoj stranici
            page = self.grid_index // self.grid_page_size
            start = page * self.grid_page_size
            end = start + self.grid_page_size

            if start <= index < end:
                slot = index - start
                if 0 <= slot < self.grid_page_size:
                    if self.grid_pixmaps[slot].instance:
                        self.grid_pixmaps[slot].instance.setPixmap(pixmap)
        except Exception as e:
            print(f"[CiefpYouTube] Thumb update error: {e}")

    def okClicked(self):
        if not self.playlist or self.grid_index >= len(self.playlist):
            return

        current_video = self.playlist[self.grid_index]

        # Pronađi pravi index u originalnoj listi
        for i, v in enumerate(self.playlist):
            if v.get('url') == current_video.get('url'):
                self.index = i
                break

        try:
            with open(SETTINGS_FILE, 'r') as f:
                settings = json.load(f)
                mode = settings.get('playback_mode', 'ask')
        except:
            mode = 'ask'

        if mode == 'ask':
            choices = [
                ("▶ Play Best Video (HLS Stream, first time ~30s)", "stream_360"),
                ("▶ Play FHD 1080p (download first, ~20s)", "play_1080"),
                ("▶ Play HD 720p (download first, ~10s)", "play_720"),
                ("⬇ Download MP4 (Best Quality)", "download_mp4"),
                ("⬇ Download Audio (M4A)", "download_mp3"),
                ("▶ Play entire playlist (HLS Stream)", "playlist"),
            ]
            self.session.openWithCallback(self.choiceCallback, ChoiceBox,
                                          title="Select playback mode:", list=choices)
            return

        self._execute_playback_mode(mode, current_video)

    def _execute_playback_mode(self, mode, video):
        if mode == "stream_360":
            self.closeAndPlay(video.get('url'), video.get('title', 'Video'))
        elif mode == "play_1080":
            self.session.open(PreDownloadPlayer, video, quality="1080")
        elif mode == "play_720":
            self.session.open(PreDownloadPlayer, video, quality="720")
        elif mode == "download_mp4":
            from .ytdownloader import YouTubeDownloaderScreen
            self.session.open(YouTubeDownloaderScreen, selected_videos=[video])
        elif mode == "download_mp3":
            from .ytdownloader import YouTubeDownloaderScreen
            self.session.open(YouTubeDownloaderScreen, selected_videos=[video])
        else:
            self.closeAndPlay(video.get('url'), video.get('title', 'Video'))

    def choiceCallback(self, answer):
        if not answer:
            return

        mode = answer[1]
        current_video = self.playlist[self.index]

        if mode == "stream_360":
            self.closeAndPlay(current_video.get('url'), current_video.get('title', 'Video'))
        elif mode == "play_1080":
            self.session.open(PreDownloadPlayer, current_video, quality="1080")
        elif mode == "play_720":
            self.session.open(PreDownloadPlayer, current_video, quality="720")
        elif mode == "download_mp4":
            from .ytdownloader import YouTubeDownloaderScreen
            self.session.open(YouTubeDownloaderScreen, selected_videos=[current_video])
        elif mode == "download_mp3":
            from .ytdownloader import YouTubeDownloaderScreen
            self.session.open(YouTubeDownloaderScreen, selected_videos=[current_video])
        elif mode == "playlist":
            self.session.open(CiefpPlaylistPlayer, self.playlist, self.index)

    def closeAndPlay(self, orig_url, title):
        # 1. Proveri keš
        cached = get_cached_url(orig_url)
        if cached and cached.startswith("http"):
            self._play_unified_stream(cached, title)
            return

        self["status"].setText("Extracting stream (please wait)...")

        def worker():
            # 2. Koristi extract_with_ytdlp koji vraća JEDAN URL (video+audio zajedno)
            # Ovo garantuje kompatibilnost i sa 4097 i sa 5002 plejerom
            direct_url, err = extract_with_ytdlp(orig_url)
            from twisted.internet import reactor

            if direct_url:
                set_cached_url(orig_url, direct_url)
                reactor.callFromThread(self._play_unified_stream, direct_url, title)
            else:
                reactor.callFromThread(self._play_error_short, orig_url, title, err or "no URL")

        threading.Thread(target=worker, daemon=True).start()

    def _play_unified_stream(self, stream_url, title):
        """Pusti stream i zatvori grid da bi plejer preuzeo ekran."""
        try:
            # 3. KLJUČNO: Zatvori full-screen grid DA BI video plejer mogao da preuzme ekran
            self.close()
            time.sleep(0.3)  # Kratka pauza da Enigma2 oslobodi grafičke resurse

            # 4. Uzmi podešeni plejer iz settings (4097 ili 5002)
            player_type = int(get_player_type())

            # 5. Pokreni reprodukciju
            ref = eServiceReference(player_type, 0, stream_url)
            ref.setName(title)
            self.session.nav.playService(ref)

        except Exception as e:
            print(f"[CiefpYouTube] Error playing unified stream: {e}")

    def _play_error_short(self, orig_url, title, err):
        log_broken_link(orig_url, title, str(err)[:100])
        if "members-only" in err or "Join this channel" in err:
            self["status"].setText("Video is for members only. Skipping...")
        else:
            self["status"].setText(f"Error: {str(err)[:100]}")

    def _play_direct(self, direct_url, title):
        """Pusti direktan MP4 URL (single stream, bez .mpd komplikacija)."""
        try:
            # 1. Zatvori ekran pre puštanja videa (KLJUČNO za full-screen)
            self.close()
            time.sleep(0.3)

            # 2. Koristi igrač podešen u settings (4097 ili 5002)
            # Pošto je direct_url sada single-stream MP4, radiće u oba bez problema
            player_type = int(get_player_type())
            ref = eServiceReference(player_type, 0, direct_url)
            ref.setName(title)
            self.session.nav.playService(ref)

        except Exception as e:
            print(f"[CiefpYouTube] Error playing direct URL: {e}")

# ============================================================
# CIEFP PLAYLIST PLAYER - sekvencijalna reprodukcija playliste
# ============================================================
class CiefpPlaylistPlayer(Screen):
    def __init__(self, session, playlist, start_index=0):
        alpha_hex = get_mini_skin_opacity()
        self.skin = f"""
        <screen position="center,0" size="1920,160" title="CiefpYouTube Playlist" backgroundColor="#ff000000" flags="wfNoBorder">
            <eLabel position="0,0" size="1920,160" backgroundColor="#{alpha_hex}00000e" zPosition="1" />

            <!-- LEVA STRANA (Tekstovi) -->
            <eLabel text="NOW PLAYING:" position="50,20" size="180,40" font="Regular;22" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />
            <widget name="title" position="240,15" size="1100,50" font="Regular;30" foregroundColor="#ffffff" backgroundColor="#{alpha_hex}00000e" transparent="1" zPosition="2" />
            <eLabel text="NEXT:" position="50,75" size="180,40" font="Regular;20" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />
            <widget name="next_title" position="240,72" size="1100,40" font="Regular;24" foregroundColor="#ffcc00" backgroundColor="#{alpha_hex}00000e" transparent="1" zPosition="2" />
            <widget name="playlist_info" position="50,120" size="300,30" font="Regular;22" foregroundColor="#00ffcc" backgroundColor="transparent" transparent="1" zPosition="2" />
            <widget name="status" position="900,120" size="500,30" font="Regular;22" halign="left" foregroundColor="#ffcc00" backgroundColor="transparent" transparent="1" zPosition="2" />    
            <widget name="controls" position="240,120" size="700,30" font="Regular;22" foregroundColor="#03fc1c" backgroundColor="#{alpha_hex}00000e" transparent="1" zPosition="2" />

            <!-- DESNA STRANA (Vreme i Ikonice) -->
            <widget name="duration" position="1350,115" size="180,40" font="Regular;30" halign="right" foregroundColor="#00ffcc" backgroundColor="transparent" transparent="1" zPosition="2"/>
            <widget name="time" position="1550,110" size="300,50" font="Regular;36" halign="right" foregroundColor="#ffffff" backgroundColor="transparent" transparent="1" zPosition="2"/>

            <!-- IKONICE ZA REZOLUCIJU I YOUTUBE -->
            <widget name="res_icon" position="1600,10" size="100,100" alphatest="blend" zPosition="3" />
            <widget name="yt_icon" position="1720,15" size="160,80" alphatest="blend" zPosition="3" />
        </screen>
        """
        Screen.__init__(self, session)
        self.session = session
        self.playlist = playlist
        self.index = start_index
        self.play_count = 0

        # 1. PRVO kreiraj widgete (Pixmap)
        self["res_icon"] = Pixmap()
        self["yt_icon"] = Pixmap()
        self.resolution = ""

        # 2. ZATIM ih sakrij
        self["res_icon"].hide()
        self["yt_icon"].hide()

        # 3. Ostali labeli
        self["title"] = Label("Loading...")
        self["next_title"] = Label("")
        self["status"] = Label("")
        self["playlist_info"] = Label("")
        self["controls"] = Label("OK: Pause | ▲/▼: Previous/Next | EXIT: Exit playlist")
        self["time"] = Label("")
        self["duration"] = Label("--:--")

        self["actions"] = ActionMap(["SetupActions", "DirectionActions"], {
            "cancel": self.handleExit,
            "ok": self.pauseToggle,
            "down": self.nextVideo,
            "up": self.prevVideo
        }, -1)

        self.time_timer = eTimer()
        self.time_timer.callback.append(self.updateTime)
        self.time_timer.start(1000)

        self.playlist_timer = eTimer()
        try:
            self.playlist_timer.callback.append(self.playlistTimerCallback)
        except:
            self.playlist_timer.timeout.connect(self.playlistTimerCallback)

        # Umesto self.startExtraction() na kraju __init__, stavi:
        self.onLayoutFinish.append(self.startExtraction)

    def updateTime(self):
        try:
            import time
            self["time"].setText(time.strftime("%H:%M:%S"))
        except:
            pass

    def _update_resolution_icon(self):
        """Prepoznaje rezoluciju na osnovu HLS linka i postavlja odgovarajuću ikonicu."""
        if not self.resolution:
            if self["res_icon"].instance:
                self["res_icon"].hide()
            return

        if not self["res_icon"].instance:
            return  # Ako instance još nije spreman, preskoči

        self["res_icon"].show()
        if "1080" in self.resolution or "2160" in self.resolution or "1440" in self.resolution:
            icon = "FHD.png"
        elif "720" in self.resolution:
            icon = "HD.png"
        else:
            icon = "SD.png"

        path = f"/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/icons/{icon}"
        if os.path.exists(path):
            self["res_icon"].instance.setPixmap(LoadPixmap(path))
        else:
            self["res_icon"].hide()

    def _update_yt_icon(self):
        """Prikazuje mali YouTube logo."""
        if not self["yt_icon"].instance:
            return  # Ako instance još nije spreman, preskoči

        path = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/icons/yt_icon.png"
        if os.path.exists(path):
            self["yt_icon"].instance.setPixmap(LoadPixmap(path))
            self["yt_icon"].show() # <-- Dodaj ovo obavezno

    def _extract_resolution_from_url(self, url):
        """Pokušava da izvuče rezoluciju iz HLS linka (itag)."""
        import re
        # itag/137 = 1080p, itag/136 = 720p, itag/135 = 480p
        if "itag/137" in url or "itag/248" in url or "itag/299" in url:
            return "1080"
        elif "itag/136" in url or "itag/247" in url or "itag/298" in url:
            return "720"
        elif "itag/135" in url or "itag/134" in url or "itag/133" in url:
            return "480"
        # Ako ne možemo da nađemo itag, pretraži tekst
        match = re.search(r'(1080|720|480)', url)
        if match:
            return match.group(1)
        return "1080"  # Default

    def startExtraction(self):
        self.playlist_timer.stop()
        self.play_count = 0
        if self.index >= len(self.playlist):
            self.handleExit()
            return

        current_video = self.playlist[self.index]
        url = current_video.get('url')
        title = current_video.get('title', 'Video')
        self["title"].setText(title)

        if self.index + 1 < len(self.playlist):
            self["next_title"].setText(self.playlist[self.index + 1].get('title', ''))
        else:
            self["next_title"].setText("End playlist")

        self["playlist_info"].setText(f"Song: {self.index + 1} of {len(self.playlist)}")

        if self.index + 1 < len(self.playlist):
            self.preload_next(self.playlist, self.index + 1)
        # Provera keša
        cached = get_cached_url(url)
        if cached and cached.startswith("http"):
            # Izvuci rezoluciju iz keširanog linka
            self.resolution = self._extract_resolution_from_url(cached)
            self._update_resolution_icon()
            self._play_hls(cached, title)
            return

        self["status"].setText("Extracting...")

        def worker():
            hls_url, err = extract_hls_url(url, load_quality_setting())
            from twisted.internet import reactor
            if hls_url:
                set_cached_url(url, hls_url)
                reactor.callFromThread(self._play_hls, hls_url, title)
            else:
                reactor.callFromThread(self._play_error, url, title, err or "no URL")

        threading.Thread(target=worker, daemon=True).start()

    def _play_hls(self, hls_url, title):
        try:
            # Postavi rezoluciju i osveži ikonice
            self.resolution = self._extract_resolution_from_url(hls_url)
            self._update_resolution_icon()
            self._update_yt_icon()

            ref = eServiceReference(4097, 0, hls_url)
            ref.setName(title)
            self.session.nav.playService(ref)
            self["status"].setText("")
            self.playlist_timer.start(1000, False)
        except Exception as e:
            print(f"[CiefpYouTube] Play error: {e}")
            self.showError(str(e)[:30])

    def preload_next(self, playlist, next_index):
        """Preload samo sledećeg videa."""
        def worker():
            if next_index >= len(playlist):
                return
            video = playlist[next_index]
            url = video.get('url')
            if not url:
                return
            if get_cached_url(url):
                return
            hls_url, err = extract_hls_url(url, load_quality_setting())
            if hls_url:
                set_cached_url(url, hls_url)
                print(f"[CiefpYouTube] Preloaded HLS for: {video.get('title', '')[:40]}")
        threading.Thread(target=worker, daemon=True).start()

    def _play_direct(self, direct_url, title):
        """Pusti direktan MP4 URL (sa ili bez SUBURI separatora)."""
        try:
            # Proveri da li je SUBURI format (video+audio odvojeno)
            if '#SUBURI#' in direct_url:
                # Kreiraj lokalni MPD fajl kao originalni plugin
                video_url, audio_url = direct_url.split('#SUBURI#', 1)
                mpd_path = create_mpd_file(video_url, audio_url, title)
                if mpd_path:
                    ref = eServiceReference(4097, 0, mpd_path)
                    ref.setName(title)
                    self.session.nav.playService(ref)
                    return

            # Single stream - pusti direktno
            ref = eServiceReference(4097, 0, direct_url)
            ref.setName(title)
            self.session.nav.playService(ref)
        except Exception as e:
            print(f"[CiefpYouTube] Error playing direct URL: {e}")

    def _play_error(self, orig_url, title, err):
        print(f"[CiefpYouTube] Extract failed: {err}")
        log_broken_link(orig_url, title, str(err)[:100])
        self["status"].setText(f"Error: {str(err)[:40]}. Skipping...")
        self.nextVideo()

    def playlistTimerCallback(self):
        self.play_count += 1
        if self.play_count < 2:
            return

        try:
            service = self.session.nav.getCurrentService()
            if not service:
                self.nextVideo()
                return

            seek = service.seek()
            if seek:
                length = seek.getLength()
                position = seek.getPlayPosition()
                if length and position:
                    length_secs = int(length[1] / 90000)
                    position_secs = int(position[1] / 90000)
                    if length_secs > 0 and length_secs < 43200:
                        remaining = length_secs - position_secs
                        if 0 <= remaining < 43200:
                            mins = int(remaining // 60)
                            secs = int(remaining % 60)
                            self["duration"].setText("-%02d:%02d" % (mins, secs))
                            if remaining <= 3:
                                self.nextVideo()
                                return
        except Exception as e:
            print(f"[CiefpYouTube] Timer error: {e}")

    def nextVideo(self):
        self.playlist_timer.stop()
        self["status"].setText("Loading next song...")
        if self.index < len(self.playlist) - 1:
            self.index += 1
            self.startExtraction()
        else:
            self.handleExit()

    def prevVideo(self):
        self.playlist_timer.stop()
        if self.index > 0:
            self.index -= 1
            self.startExtraction()

    def pauseToggle(self):
        try:
            service = self.session.nav.getCurrentService()
            if service and hasattr(service, 'pause'):
                service.pause()
                self["controls"].setText("PAUSED | OK: Continue | ▲/▼: Change | EXIT: Exit")
        except:
            pass

    def showError(self, error_msg):
        if hasattr(self, 'playlist') and self.index < len(self.playlist):
            current_video = self.playlist[self.index]
            log_broken_link(
                current_video.get('url', 'unknown'),
                current_video.get('title', 'unknown'),
                error_msg
            )
        self["title"].setText(f"Error: {error_msg}. Skipping...")
        self.nextVideo()

    def handleExit(self):
        self.playlist_timer.stop()
        self.session.nav.stopService()
        self.close()


# ============================================================
# PRE-DOWNLOAD PLAYER - skida FHD pa pušta
# ============================================================
class PreDownloadPlayer(Screen):
    """Screen koji skida FHD fajl preko yt-dlp pa ga pušta.
    Prikazuje progress bar dok skida, pa automatski startuje reprodukciju."""

    skin = """
        <screen position="center,center" size="1280,720" title="CiefpYouTube FHD Preload" backgroundColor="#660033" flags="wfNoBorder">
            <eLabel position="0,0" size="1280,100" backgroundColor="#1a1a1a" zPosition="-1" />
            <eLabel text="..:: CiefpYouTube FHD Preload ::.." position="40,25" size="800,50" font="Regular;32" foregroundColor="#ffcc00" backgroundColor="#1a1a1a" transparent="1" />

            <widget name="title_label" position="40,140" size="1200,60" font="Regular;28" foregroundColor="#ffffff" backgroundColor="#1a1a1a" transparent="1" />

            <eLabel position="40,220" size="1200,30" backgroundColor="#000000" zPosition="1" />
            <widget name="progress_bar" position="40,220" size="1200,30" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/icons/progress.png" backgroundColor="#000000" zPosition="2" />

            <widget name="status" position="40,270" size="1200,40" font="Regular;24" foregroundColor="#00ffcc" backgroundColor="#1a1a1a" transparent="1" />
            <widget name="info" position="40,320" size="1200,40" font="Regular;22" foregroundColor="#ffcc00" backgroundColor="#1a1a1a" transparent="1" />

            <eLabel position="0,620" size="1280,100" backgroundColor="#1a1a1a" zPosition="-1" />
            <eLabel position="40,650" size="30,30" backgroundColor="#ff0000" zPosition="2" />
            <eLabel text="EXIT: Cancel download" position="85,650" size="600,40" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#1a1a1a" transparent="1" />
        </screen>
    """

    def __init__(self, session, video, quality="1080"):
        Screen.__init__(self, session)
        self.session = session
        self.video = video
        self.quality = quality
        self.url = video.get('url')
        self.title = video.get('title', 'Unknown')
        self.download_path = self._get_cache_path()
        self.output_file = None
        self.download_process = None
        self.is_cancelled = False
        self.play_file_path = None

        self["title_label"] = Label(self.title[:80])
        self["progress_bar"] = ProgressBar()
        self["status"] = Label("Preparing download...")
        self["info"] = Label("")

        self["actions"] = ActionMap(["SetupActions"], {
            "cancel": self.cancel_download,
        }, -1)

        self.onLayoutFinish.append(self.start_download)

    # ==================== CACHE PATH ====================
    def _get_cache_path(self):
        """Uzima cache path iz settings, kreira folder ako ne postoji."""
        try:
            with open(SETTINGS_FILE, 'r') as f:
                data = json.load(f)
                path = data.get('cache_path', '/hdd/movie/YouTube_Cache/')
        except:
            path = '/hdd/movie/YouTube_Cache/'

        if not os.path.exists(path):
            try:
                os.makedirs(path)
            except Exception as e:
                print(f"[PreDownloadPlayer] Cannot create {path}: {e}, using /tmp fallback")
                path = '/tmp/ciefp_yt_cache/'
                if not os.path.exists(path):
                    try:
                        os.makedirs(path)
                    except:
                        pass
        return path

    # ==================== DOWNLOAD ====================
    def start_download(self):
        """Pokreće download u pozadinskom thread-u (ne blokira UI)."""
        threading.Thread(target=self._download_worker, daemon=True).start()

    def _download_worker(self):
        """Thread koji skida fajl preko yt-dlp."""
        safe_title = self._safe_filename(self.title)
        self.output_file = os.path.join(self.download_path, f"{safe_title}.mp4")
        output_template = os.path.join(self.download_path, f"{safe_title}.%(ext)s")

        # Format prema kvalitetu - forsira H.264 (avc1) za Enigma2 kompatibilnost
        if self.quality == "1080":
            fmt = ('bestvideo[height<=1080][vcodec^=avc1]+bestaudio[ext=m4a]/'
                   'bestvideo[height<=1080][vcodec^=avc1]+bestaudio/'
                   'best[height<=1080][vcodec^=avc1]/best')
        elif self.quality == "720":
            fmt = ('bestvideo[height<=720][vcodec^=avc1]+bestaudio[ext=m4a]/'
                   'bestvideo[height<=720][vcodec^=avc1]+bestaudio/'
                   'best[height<=720][vcodec^=avc1]/best')
        else:
            fmt = 'best[height<=480]/best'

        cmd = [
            'yt-dlp',
            '-f', fmt,
            '--merge-output-format', 'mp4',
            '-o', output_template,
            '--no-warnings',
            '--newline',
            '--retries', '3',
            '--no-overwrites',
            '--no-playlist',
            '--js-runtimes', 'node',
            self.url
        ]

        try:
            from twisted.internet import reactor

            self.download_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1
            )

            for line in self.download_process.stdout:
                if self.is_cancelled:
                    try:
                        self.download_process.kill()
                    except:
                        pass
                    return

                line = line.strip()

                if '[download]' in line and '%' in line:
                    try:
                        percent_str = line.split('%')[0].split()[-1]
                        percent = float(percent_str)
                        reactor.callFromThread(self.update_progress, percent, line)
                    except:
                        pass
                elif '[Merger]' in line:
                    reactor.callFromThread(self.update_status, "Merging video+audio (ffmpeg)...")
                elif '[download]' in line and 'Destination' in line:
                    reactor.callFromThread(self.update_status, "Starting download...")

            self.download_process.wait()

            if self.is_cancelled:
                return

            if os.path.exists(self.output_file):
                reactor.callFromThread(self.download_complete)
            else:
                found = False
                try:
                    for f in os.listdir(self.download_path):
                        if safe_title in f and (f.endswith('.mp4') or f.endswith('.mkv') or f.endswith('.webm')):
                            self.output_file = os.path.join(self.download_path, f)
                            found = True
                            break
                except:
                    pass

                if found:
                    reactor.callFromThread(self.download_complete)
                else:
                    reactor.callFromThread(self.download_failed, "Output file not found after download")

        except Exception as e:
            from twisted.internet import reactor
            reactor.callFromThread(self.download_failed, str(e)[:100])

    # ==================== UI CALLBACKS ====================
    def update_progress(self, percent, raw_line):
        self["progress_bar"].setValue(int(percent))
        try:
            if ' at ' in raw_line:
                speed_part = raw_line.split(' at ')[1].split(' ETA')[0].strip()
                self["info"].setText(f"Speed: {speed_part}")
        except:
            pass

    def update_status(self, text):
        self["status"].setText(text)

    def download_complete(self):
        """Download gotov - pusti fajl."""
        print("[PreDownloadPlayer-DEBUG] download_complete() CALLED")
        print(f"[PreDownloadPlayer-DEBUG] output_file = {self.output_file}")
        print(f"[PreDownloadPlayer-DEBUG] file exists = {os.path.exists(self.output_file) if self.output_file else 'N/A'}")

        self["status"].setText("Download complete! Starting playback...")
        self["progress_bar"].setValue(100)
        self["info"].setText("")

        # POZOVI DIREKTNO bez callLater
        print("[PreDownloadPlayer-DEBUG] Calling _play_file() directly...")
        self._play_file()

    def download_failed(self, error_msg):
        """Greška - prikaži i zatvori."""
        self["status"].setText(f"Download failed: {error_msg}")
        try:
            log_broken_link(self.url, self.title, f"PreDownload failed: {error_msg}")
        except:
            pass
        from twisted.internet import reactor
        reactor.callLater(3, self.close)

    # ==================== PLAYBACK ====================
    def _play_file(self):
        """Pusti skinuti fajl i pokreni CacheManager monitoring."""
        print("[PreDownloadPlayer-DEBUG] _play_file() CALLED")

        try:
            if not hasattr(self, 'output_file') or not self.output_file:
                print("[PreDownloadPlayer-DEBUG] ERROR: output_file not set!")
                self["status"].setText("Error: output file not found")
                return

            print(f"[PreDownloadPlayer-DEBUG] output_file = {self.output_file}")

            if not os.path.exists(self.output_file):
                print(f"[PreDownloadPlayer-DEBUG] ERROR: file does not exist: {self.output_file}")
                self["status"].setText("Error: file not found on disk")
                return

            try:
                size = os.path.getsize(self.output_file)
                print(f"[PreDownloadPlayer-DEBUG] file size = {size} bytes ({size / 1024 / 1024:.2f} MB)")
            except Exception as e:
                print(f"[PreDownloadPlayer-DEBUG] Cannot get file size: {e}")

            self.play_file_path = self.output_file

            player_type = get_player_type()
            print(f"[PreDownloadPlayer-DEBUG] player_type = '{player_type}'")

            # Zatvori screen PRE puštanja
            print("[PreDownloadPlayer-DEBUG] Closing screen BEFORE playService...")
            self.close()
            print("[PreDownloadPlayer-DEBUG] Screen closed")

            # Kratka pauza da se screen zatvori
            import time
            time.sleep(0.3)

            # Pusti fajl
            print(f"[PreDownloadPlayer-DEBUG] Creating eServiceReference(4097, 0, '{self.output_file}')")
            ref = eServiceReference(4097, 0, self.output_file)
            ref.setName(self.title)

            print("[PreDownloadPlayer-DEBUG] Calling session.nav.playService()...")
            self.session.nav.playService(ref)
            print("[PreDownloadPlayer-DEBUG] playService() returned OK")

            # CacheManager
            try:
                print("[PreDownloadPlayer-DEBUG] Starting CacheManager...")
                cache_mgr = CacheManager()
                cache_mgr.start_monitoring(self.play_file_path, self.session)
                print("[PreDownloadPlayer-DEBUG] CacheManager started")
            except Exception as e:
                print(f"[PreDownloadPlayer-DEBUG] CacheManager error: {e}")

        except Exception as e:
            print(f"[PreDownloadPlayer-DEBUG] EXCEPTION in _play_file: {e}")
            import traceback
            traceback.print_exc()
            
    # ==================== UTILS ====================
    def _safe_close(self):
        """Bezbedno zatvaranje screena - sprečava 'execing' grešku."""
        print("[PreDownloadPlayer-DEBUG] _safe_close() CALLED")
        try:
            self.close()
            print("[PreDownloadPlayer-DEBUG] self.close() OK")
        except Exception as e:
            print(f"[PreDownloadPlayer-DEBUG] close() error: {e}")
    # ==================== UTILS ====================
    def _safe_filename(self, title):
        """Konvertuje naslov u siguran naziv fajla."""
        safe = "".join([c for c in title if c.isalnum() or c in (' ', '-', '_', '.', "'")]).strip()
        if len(safe) > 100:
            safe = safe[:100]
        return safe

    # ==================== CANCEL ====================
    def cancel_download(self):
        """Prekida download i briše delimičan fajl."""
        print("[PreDownloadPlayer] Cancelling download...")
        self.is_cancelled = True

        if self.download_process:
            try:
                self.download_process.kill()
            except:
                pass

        try:
            if self.output_file and os.path.exists(self.output_file):
                os.remove(self.output_file)
            for f in os.listdir(self.download_path):
                if '.part' in f or '.ytdl' in f:
                    try:
                        os.remove(os.path.join(self.download_path, f))
                    except:
                        pass
        except Exception as e:
            print(f"[PreDownloadPlayer] Cleanup error: {e}")

        self.close()