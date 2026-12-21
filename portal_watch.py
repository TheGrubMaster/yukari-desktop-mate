"""User-selected application-window capture through XDG ScreenCast/PipeWire.

No desktop-wide capture, persistent permissions, remote-input portal, or files
containing screen pixels.  This independent mode does not infer window focus.
"""
import os
import shutil
import subprocess
import threading
import time
import uuid

from gi.repository import Gio, GLib
from PIL import Image
from map_watch import map_box

from screen_watch import ScreenWatcher, EventGate, PROFILE_SETTINGS, read_hud, read_hud_contrast, scan_delay

BUS="org.freedesktop.portal.Desktop"
OBJECT="/org/freedesktop/portal/desktop"
CAST="org.freedesktop.portal.ScreenCast"
REQUEST="org.freedesktop.portal.Request"
SESSION="org.freedesktop.portal.Session"
WINDOW=2


class PortalError(RuntimeError):
    """A safe, user-facing status; never includes external raw error text."""


def select_window_stream(results):
    streams=results.get("streams",[])
    if len(streams)!=1:
        raise PortalError("Select exactly one War Thunder application window.")
    node,props=streams[0]
    if props.get("source_type",WINDOW)!=WINDOW:
        raise PortalError("Monitor sharing is not allowed. Select the War Thunder window.")
    if not isinstance(node,int) or node<=0:
        raise PortalError("The desktop did not provide a usable video stream.")
    return node,props.get("pipewire-serial")


def rgb_image(width,height,stride,raw,offset=0):
    """Respect video-row padding and copy only the currently sampled RGB frame."""
    if not (1<=width<=16384 and 1<=height<=16384 and stride>=width*3 and offset>=0):
        raise PortalError("Unexpected video frame layout.")
    if len(raw)<offset+stride*(height-1)+width*3:
        raise PortalError("Incomplete video frame.")
    # Pillow expects padding on the final row too.
    data=raw[offset:offset+stride*height]
    if len(data)<stride*height:
        data+=b"\x00"*(stride*height-len(data))
    return Image.frombytes("RGB",(width,height),data,"raw","RGB",stride,1)


def rgb_region(buffer,width,height,stride,offset,box):
    """Extract only the rows containing the requested crop, including stride."""
    if not (1<=width<=16384 and 1<=height<=16384 and stride>=width*3 and offset>=0):
        raise PortalError("Unexpected video frame layout.")
    x0,y0,x1,y1=box
    if not (0<=x0<x1<=width and 0<=y0<y1<=height):
        raise PortalError("Invalid capture region.")
    start=offset+y0*stride
    length=min(buffer.get_size()-start,stride*(y1-y0))
    if length<stride*(y1-y0-1)+width*3:
        raise PortalError("Incomplete video frame.")
    raw=buffer.extract_dup(start,length)
    return rgb_image(width,y1-y0,stride,raw).crop((x0,0,x1,y1-y0))


class PortalSession:
    """One explicit, temporary ScreenCast session on a private thread context."""
    def __init__(self,stop_event):
        self.stop_event=stop_event
        self.context=GLib.MainContext.new()
        self.bus=None
        self.session=None
        self.closed=False
        self.subs=[]
        self.responses={}
        self.pending=None
        self.entered=False

    def __enter__(self):
        self.context.push_thread_default()
        self.entered=True
        try:
            self.bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
            # Subscribe before calling to avoid the Request::Response race.
            self.subs.append(self.bus.signal_subscribe(
                BUS,REQUEST,"Response",None,None,Gio.DBusSignalFlags.NONE,self._response))
            return self
        except BaseException:
            self.__exit__(None,None,None)
            raise

    def _response(self,connection,sender,path,iface,signal,parameters,*_):
        if len(self.responses)<32:
            self.responses[path]=parameters.unpack()

    def _session_closed(self,*_):
        self.closed=True

    def pump(self):
        while self.context.pending():
            self.context.iteration(False)

    def call(self,path,iface,method,parameters,reply=None,timeout=5000):
        return self.bus.call_sync(BUS,path,iface,method,parameters,
            GLib.VariantType.new(reply) if reply else None,Gio.DBusCallFlags.NONE,timeout,None)

    def property(self,name):
        return self.call(OBJECT,"org.freedesktop.DBus.Properties","Get",
            GLib.Variant("(ss)",(CAST,name)),"(v)").unpack()[0]

    def _close(self,path,iface):
        if path and self.bus:
            try: self.call(path,iface,"Close",None,"()",timeout=1500)
            except GLib.Error: pass

    def request(self,method,signature,prefix,options):
        if self.stop_event.is_set() or self.closed:
            raise PortalError("Window sharing stopped.")
        token="yukari_"+uuid.uuid4().hex
        options={**options,"handle_token":GLib.Variant("s",token)}
        # Keep the expected path so we can cancel even if the method fails.
        sender=self.bus.get_unique_name().lstrip(":").replace(".","_")
        self.pending=f"{OBJECT}/request/{sender}/{token}"
        try:
            reply=self.call(OBJECT,CAST,method,GLib.Variant(signature,(*prefix,options)),"(o)")
            self.pending=reply.unpack()[0]
            deadline=time.monotonic()+180.
            while not self.stop_event.is_set() and not self.closed and time.monotonic()<deadline:
                self.pump()
                if self.pending in self.responses:
                    code,results=self.responses.pop(self.pending)
                    self.pending=None
                    if code==0: return results
                    if code==1: raise PortalError("Window sharing cancelled. Click Share War Thunder window to try again.")
                    raise PortalError("The desktop portal denied or could not start window sharing.")
                self.stop_event.wait(.04)
            raise PortalError("Window sharing stopped or the selection timed out.")
        finally:
            if self.pending:
                self._close(self.pending,REQUEST)
                self.pending=None

    def open(self):
        if not int(self.property("AvailableSourceTypes"))&WINDOW:
            raise PortalError("This desktop's portal cannot share individual windows. Use X11 or a window-sharing-capable portal.")
        version=int(self.property("version"))
        token="yukari_"+uuid.uuid4().hex
        # The token makes the session path predictable even if creation is cancelled.
        sender=self.bus.get_unique_name().lstrip(":").replace(".","_")
        self.session=f"{OBJECT}/session/{sender}/{token}"
        created=self.request("CreateSession","(a{sv})",(),
            {"session_handle_token":GLib.Variant("s",token)})
        if not isinstance(created.get("session_handle"),str):
            raise PortalError("The desktop did not create a capture session.")
        self.session=created["session_handle"]
        self.subs.append(self.bus.signal_subscribe(
            BUS,SESSION,"Closed",self.session,None,Gio.DBusSignalFlags.NONE,self._session_closed))
        options={"types":GLib.Variant("u",WINDOW),"multiple":GLib.Variant("b",False)}
        if version>=4:
            options["persist_mode"]=GLib.Variant("u",0)
        # Default cursor mode is hidden; leave it at the portal's default.
        self.request("SelectSources","(oa{sv})",(self.session,),options)
        started=self.request("Start","(osa{sv})",(self.session,""),{})
        node,serial=select_window_stream(started)
        self.pump()
        if self.closed or self.stop_event.is_set():
            raise PortalError("Window sharing stopped.")
        result,fds=self.bus.call_with_unix_fd_list_sync(
            BUS,OBJECT,CAST,"OpenPipeWireRemote",GLib.Variant("(oa{sv})",(self.session,{})),
            GLib.VariantType.new("(h)"),Gio.DBusCallFlags.NONE,5000,None,None)
        if fds is None:
            raise PortalError("The desktop did not provide a PipeWire connection.")
        return node,serial,fds.get(result.unpack()[0])

    def __exit__(self,*_):
        if self.bus:
            if self.pending: self._close(self.pending,REQUEST)
            self._close(self.session,SESSION)
            for sub in self.subs:
                self.bus.signal_unsubscribe(sub)
            self.subs.clear()
        if self.entered:
            self.context.pop_thread_default()
            self.entered=False


def pipeline_description(valve=True):
    # Drop surplus frames before queueing, scaling or colour conversion.
    # Limit the working resolution before pixels cross into the Python worker.
    gate="valve name=visual_gate drop=false ! " if valve else ""
    return ("pipewiresrc name=source ! videorate drop-only=true max-rate=1 ! "
            "queue max-size-buffers=1 max-size-bytes=0 max-size-time=0 leaky=downstream ! "
            +gate+"videoscale method=bilinear add-borders=false ! "
            "video/x-raw,width=(int)[1,1440],height=(int)[1,900],pixel-aspect-ratio=(fraction)1/1 ! "
            "videoconvert ! video/x-raw,format=RGB ! "
            "appsink name=frames max-buffers=1 drop=true sync=false enable-last-sample=false")


class PipeWireFrames:
    """GStreamer latest-frame sink. Sample at OCR speed, never record video."""
    @staticmethod
    def load():
        try:
            import gi
            gi.require_version("Gst","1.0")
            gi.require_version("GstVideo","1.0")
            from gi.repository import Gst,GstVideo
            Gst.init(None)
            for plugin in ("pipewiresrc","videoconvert","appsink","queue","videorate","videoscale"):
                if not Gst.ElementFactory.find(plugin):
                    raise PortalError("Install gst-plugin-pipewire and gst-plugins-base for window sharing.")
            return Gst,GstVideo
        except (ImportError,ValueError):
            raise PortalError("Install gstreamer, gst-plugins-base and gst-plugin-pipewire for window sharing.") from None

    def __init__(self,node,serial,fd,modules):
        self.Gst,self.Video=modules
        self.pipeline=None
        self.sink=None
        self.valve=None
        self.convert_enabled=True
        self.fd=fd
        Gst=self.Gst
        try:
            # The optional native valve drops already rate-limited frames
            # before expensive RGB conversion when the share is idle.
            valve=Gst.ElementFactory.find("valve")
            self.pipeline=Gst.parse_launch(pipeline_description(bool(valve)))
            self.valve=self.pipeline.get_by_name("visual_gate") if valve else None
            if self.valve is not None and self.valve.find_property("drop-mode"):
                self.valve.set_property("drop-mode",1)  # forward sticky events
            source=self.pipeline.get_by_name("source")
            source.set_property("fd",fd)
            if source.find_property("client-name"):
                source.set_property("client-name","Yukari")
            if source.find_property("autoconnect"):
                source.set_property("autoconnect",True)
            if source.find_property("dont-reconnect"):
                source.set_property("dont-reconnect",True)
            if serial is not None and source.find_property("target-object"):
                source.set_property("target-object",str(serial))
            else:
                source.set_property("path",str(node))
            self.sink=self.pipeline.get_by_name("frames")
            if self.pipeline.set_state(Gst.State.PLAYING)==Gst.StateChangeReturn.FAILURE:
                raise PortalError("Could not start the PipeWire video stream.")
        except BaseException:
            self.close()
            raise

    def check_alive(self):
        Gst=self.Gst
        message=self.pipeline.get_bus().pop_filtered(Gst.MessageType.ERROR|Gst.MessageType.EOS)
        if message:
            raise PortalError("Window share ended or the video stream failed. Share the game window again.")

    def set_conversion(self,enabled):
        enabled=bool(enabled)
        if enabled==self.convert_enabled: return
        self.convert_enabled=enabled
        if getattr(self,"pipeline",None) is not None:
            # Release capture demand while no visual work is required.
            state=self.Gst.State.PLAYING if enabled else self.Gst.State.PAUSED
            if self.pipeline.set_state(state)==self.Gst.StateChangeReturn.FAILURE:
                raise PortalError("Could not resume video. Share the game window again.")
        if self.valve is not None:
            if enabled:
                # Discard any queued frame from before the pause.
                self.sink.emit("try-pull-sample",0)
            self.valve.set_property("drop",not enabled)

    def frame(self,map_spec=None):
        self.check_alive()
        Gst=self.Gst
        sample=self.sink.emit("try-pull-sample",250*Gst.MSECOND)
        if sample is None: return None
        info=self.Video.VideoInfo.new_from_caps(sample.get_caps())
        buffer=sample.get_buffer()
        meta=self.Video.buffer_get_video_meta(buffer)
        stride=int(meta.stride[0] if meta else info.stride[0])
        offset=int(meta.offset[0] if meta else info.offset[0])
        if map_spec is not None:
            size=(info.width,info.height)
            return rgb_region(buffer,*size,stride,offset,map_box(*size,*map_spec)),size
        raw=buffer.extract_dup(0,buffer.get_size())
        return rgb_image(info.width,info.height,stride,raw,offset)

    def close(self):
        if self.pipeline is not None:
            self.pipeline.set_state(self.Gst.State.NULL)
            self.pipeline=None
        if self.fd is not None:
            try: os.close(self.fd)
            except OSError: pass
            self.fd=None


class PortalWatcher(ScreenWatcher):
    """Independent explicit-share worker with the same event interface as automatic mode."""
    def __init__(self,language="eng",interval=2.0,profile="normal",battle_config=("auto",True,"right","medium")):
        super().__init__("war_thunder",language,interval,profile,battle_config)
        self.finished=threading.Event()
        self.config=(language,self.interval,self.profile)

    def configure(self,language,interval,profile,battle_config=None):
        self.config=(language,interval,profile)
        if battle_config is not None: self.battle_config=battle_config

    def _run(self):
        frames=None
        try:
            if not shutil.which("tesseract"):
                raise PortalError("Install Tesseract OCR and the selected HUD language before sharing.")
            modules=PipeWireFrames.load()
            self._publish("Choose the War Thunder application window in the desktop's sharing dialog.")
            with PortalSession(self.stop_event) as portal:
                node,serial,fd=portal.open()
                if self.stop_event.is_set():
                    os.close(fd)
                    return
                frames=PipeWireFrames(node,serial,fd,modules)
                try:
                    gate=None
                    last_activity=time.monotonic()
                    next_scan=0.
                    last_strategy=None
                    received_at=last_activity
                    greeted=False
                    self._publish("Waiting for the shared game's video frames…")
                    while not self.stop_event.is_set():
                        portal.pump()
                        if portal.closed:
                            raise PortalError("Window sharing ended. Share War Thunder again to resume.")
                        now=time.monotonic()
                        strategy,hint=self.visual_strategy()
                        # A mode change or one-shot preview may wake a dormant
                        # visual scan without waiting out the previous interval.
                        if now<next_scan and strategy==last_strategy and not self.preview_requested.is_set():
                            self.stop_event.wait(min(.15,next_scan-now))
                            continue
                        last_strategy=strategy
                        if strategy=="idle" and not self.preview_requested.is_set():
                            frames.check_alive()
                            frames.set_conversion(False)
                            # Leave the explicit portal session open, but avoid
                            # pulling/copying frames when nothing visual is needed.
                            self.scanner.pause_visual()
                            self._publish("Screen sharing idle — direct HUD feed active.",game=True)
                            received_at=now
                            next_scan=now+max(1.0,self.config[1])
                            continue
                        frames.set_conversion(True)
                        config=self.battle_config
                        crop_only=strategy=="map" and not self.preview_requested.is_set()
                        sampled=frames.frame(config[2:4]) if crop_only else frames.frame()
                        full_size=None
                        if crop_only and sampled is not None:
                            frame,full_size=sampled
                        else:
                            frame=sampled
                        now=time.monotonic()
                        if frame is None:
                            self.stop_event.wait(.04)
                            if now-received_at>12.:
                                self._publish("No shared game frames. Restore the game window or share it again.")
                            continue
                        received_at=now
                        if full_size is None: self.sample_preview(frame)
                        language,interval,profile=self.config
                        if gate is None or profile!=gate.profile:
                            gate=EventGate(profile)
                        events=self.scanner.scan(frame,language,now,config,ocr=read_hud,secondary=read_hud_contrast if self.visual_policy[2]=="full" else None,strategy=strategy,mode_hint=hint,map_frame_size=full_size)
                        portal.pump()
                        if portal.closed or self.stop_event.is_set(): break
                        now=time.monotonic()
                        event=gate.choose(events,now)
                        if events: last_activity=now
                        elif strategy=="full" and PROFILE_SETTINGS[profile][2] and now-last_activity>=PROFILE_SETTINGS[profile][2]:
                            event="ambient"
                            last_activity=now
                        if not greeted:
                            if strategy=="full": event=event or "game_open"
                            greeted=True
                        self._publish(self.scanner.status("Watching the selected game window (local OCR)."),event or "",True)
                        next_scan=now+scan_delay(interval,now-received_at,self.visual_policy[2])
                finally:
                    frames.close()
                    frames=None
                if portal.closed and not self.stop_event.is_set():
                    self._publish("Window sharing ended. Share War Thunder again to resume.")
        except PortalError as error:
            self._publish(str(error))
        except (GLib.Error,OSError,RuntimeError,ValueError,TypeError,AttributeError,subprocess.SubprocessError):
            self._publish("Window sharing unavailable. Check PipeWire, your desktop's screen-share portal, and the OCR language.")
        finally:
            if frames is not None: frames.close()
            self.finished.set()
