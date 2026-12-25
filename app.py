import asyncio, ipaddress, json, os, queue, threading, sys, tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk, filedialog
from PIL import Image, ImageTk, ImageOps, ImageEnhance, ImageFilter, ImageDraw
import math, array, time
import pyaudio
from skin import glass, dial
from androidtvremote2 import AndroidTVRemote

# Identidad de la aplicacion para el icono en la barra de tareas de Windows.
if sys.platform == "win32":
 try:
  import ctypes
  ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Kalley.RemotePC.Desktop")
 except (AttributeError, OSError):
  pass

ROOT=Path(os.getenv("LOCALAPPDATA",str(Path.home())))/"KalleyRemotePC"
ROOT.mkdir(parents=True,exist_ok=True)
def remember(host):
 path=ROOT/"devices.json"
 try:devices=json.loads(path.read_text())
 except (OSError,ValueError):devices=[]
 if not isinstance(devices,list):devices=[]
 devices=[host]+[h for h in devices if isinstance(h,str) and h!=host]
 tmp=path.with_suffix(".tmp")
 tmp.write_text(json.dumps(devices))
 tmp.replace(path)
 return devices

BG="#151515"; PANEL="#292929"; CYAN="#eeeeee"; PINK="#888888"
KEYS={"Arriba":"KEYCODE_DPAD_UP","Abajo":"KEYCODE_DPAD_DOWN","Izquierda":"KEYCODE_DPAD_LEFT","Derecha":"KEYCODE_DPAD_RIGHT","OK":"KEYCODE_DPAD_CENTER","Inicio":"KEYCODE_HOME","Atrás":"KEYCODE_BACK","Vol +":"KEYCODE_VOLUME_UP","Vol -":"KEYCODE_VOLUME_DOWN","Silencio":"KEYCODE_VOLUME_MUTE","Encender":"KEYCODE_POWER","Play/Pausa":"KEYCODE_MEDIA_PLAY_PAUSE","Entradas":"KEYCODE_TV_INPUT","Ajustes":"KEYCODE_SETTINGS"}
class Remote:
 def __init__(self,notify):
  self.notify=notify;self.loop=asyncio.new_event_loop();self.tv=None;self.host=None;self.ready=False;self.held=set();self.voice_session=None;self.audio=None;self.audio_stream=None;self.voice_active=False;self.voice_starting=False;self.voice_detected=False
  threading.Thread(target=self.loop.run_forever,daemon=True).start()
 def run(self,coro):
  future=asyncio.run_coroutine_threadsafe(coro,self.loop)
  def done(f):
   try:f.result()
   except Exception as e:self.ready=False;self.held.clear();self.notify("Error: "+(str(e) or type(e).__name__))
  future.add_done_callback(done)
 def stop_watch(self):
  previous=getattr(self,"watch_task",None)
  if previous and not previous.done():previous.cancel()
  self.watch_task=None
 async def init(self,host):
  if self.tv is None or host!=self.host:
   self.stop_watch()
   if self.tv:self.tv.disconnect()
   self.ready=False;self.held.clear()
   self.tv=AndroidTVRemote("Kalley Remote PC",str(ROOT/"cert.pem"),str(ROOT/"key.pem"),host,enable_ime=True,enable_voice=True);self.host=host
   await self.tv.async_generate_cert_if_missing()
 async def pair(self,host):
  self.stop_watch();self.ready=False;self.held.clear()
  await self.init(host);await self.tv.async_start_pairing();self.notify("Escribe el código que aparece en la TV")
 async def finish(self,code):
  await self.tv.async_finish_pairing(code);await self.connect(self.host)
 def session_connected(self,tv):
  # Consult the existing remote session, never open a second connection just to probe.
  protocol=getattr(tv,"_remote_message_protocol",None)
  transport=getattr(protocol,"transport",None)
  lost=getattr(protocol,"on_con_lost",None)
  return bool(protocol is not None and transport is not None and not transport.is_closing() and lost is not None and not lost.done())
 async def connect(self,host):
  self.stop_watch()
  await self.init(host);self.ready=False;self.held.clear();self.notify("Conectando a "+host)
  tv=self.tv
  await asyncio.wait_for(tv.async_connect(),timeout=8)
  self.ready=True;self.notify("Conectado a "+host)
  try:remember(host)
  except OSError:self.notify("Conectado; no se pudo guardar IP")
  self.watch_task=asyncio.create_task(self.watch_connection(tv,host))
 async def watch_connection(self,tv,host):
  while self.tv is tv:
   await asyncio.sleep(10)
   if self.tv is not tv:return
   if self.session_connected(tv):
    self.ready=True
    self.notify("Conexión verificada: "+host)
    continue
   self.ready=False;self.held.clear();self.notify("Conexión perdida; reconectando...")
   try:
    await asyncio.wait_for(tv.async_connect(),timeout=8)
   except asyncio.CancelledError:raise
   except Exception as e:
    self.notify("Reconexión pendiente: "+(str(e) or type(e).__name__))
    continue
   if self.tv is not tv:return
   self.ready=True;self.notify("Reconectado a "+host)
 async def key(self,name,direction="SHORT"):
  if not self.ready:self.notify("Primero conecta la TV");return
  if direction=="START_LONG":
   if name in self.held:return
   self.held.add(name)
  elif direction=="END_LONG":
   if name not in self.held:return
   self.held.remove(name)
  self.tv.send_key_command(KEYS[name],direction)
  if direction!="END_LONG":self.notify("Enviado: "+name)
 async def type_text(self,text):
  if not self.ready:self.notify("Primero conecta la TV");return
  if not text:return
  # IME: envia el texto completo, sin convertir letras a teclas de control.
  try:self.tv.send_text(text)
  except ValueError:
   self.notify("No se pudo escribir: abre un campo de texto en la TV");return
  self.notify("Texto enviado; comprueba el campo en la TV")
 async def type_character(self,ch):
  if not self.ready:self.notify("Primero conecta la TV");return
  if ch.isascii() and ch.isdigit():
   self.tv.send_key_command("KEYCODE_"+ch)
  else:
   await self.type_text(ch)
 async def start_voice(self):
  if not self.ready or not self.tv:
   self.notify("Primero conecta la TV");return
  if self.voice_active or self.voice_starting:return
  self.voice_starting=True
  try:
   if not self.tv.is_voice_enabled:
    self.notify("La TV no admite comandos de voz en esta conexión");return
   session_id=await self.tv.start_voice()
   self.voice_session=session_id
   self.voice_detected=False
   self.audio=pyaudio.PyAudio()
   def audio_callback(in_data,frame_count,time_info,status):
    if in_data:
     # Detecta voz por nivel RMS del audio PCM16 capturado.
     try:
      samples=array.array("h",in_data)
      if samples:
       rms=math.sqrt(sum(sample*sample for sample in samples)/len(samples))
       if rms>=450:self.voice_detected=True
     except (ValueError,TypeError,ZeroDivisionError):pass
     self.loop.call_soon_threadsafe(self.tv.send_voice_chunk,in_data,session_id)
    return (None,pyaudio.paContinue)
   self.audio_stream=self.audio.open(format=pyaudio.paInt16,channels=1,rate=8000,input=True,frames_per_buffer=4096,stream_callback=audio_callback)
   self.voice_active=True
   self.notify("Micrófono activo: habla con Google Assistant")
   async def check_voice():
    await asyncio.sleep(5)
    if self.voice_active and self.voice_session==session_id and not self.voice_detected:
     self.notify("Voz no detectada en 5 segundos; micrófono apagado")
     await self.stop_voice(notify=False)
   asyncio.create_task(check_voice())
  except Exception as e:
   await self.stop_voice(notify=False)
   self.notify("No se pudo iniciar el micrófono: "+(str(e) or type(e).__name__))
  finally:
   self.voice_starting=False
 async def stop_voice(self,notify=True):
  stream=self.audio_stream;self.audio_stream=None
  audio=self.audio;self.audio=None
  session=self.voice_session;self.voice_session=None
  self.voice_active=False
  try:
   if stream:
    try:
     if stream.is_active():stream.stop_stream()
    except Exception:pass
    stream.close()
  finally:
   if audio:audio.terminate()
   if session is not None and self.tv:
    try:self.tv.end_voice(session)
    except Exception:pass
  if notify:self.notify("Micrófono detenido")
class App:
 def __init__(self):
  self.root=tk.Tk();self.set_window_icon(self.root);self.root.title("Kalley Remote PC");self.root.geometry("440x680");self.root.configure(bg=BG)
  self.events=queue.Queue();self.remote=Remote(self.events.put)
  try:saved=json.loads((ROOT/"settings.json").read_text())
  except Exception:saved={}
  self.ip=tk.StringVar(value=saved.get("ip",""));self.code=tk.StringVar();self.status=tk.StringVar(value="Sin conexión\n ");self.lines=["Sin conexión"];self.down={};self.release_jobs={};self.connection=tk.StringVar(value="✗")
  sw=self.root.winfo_screenwidth();sh=self.root.winfo_screenheight()
  self.root.geometry(f"{min(1120,sw-70)}x{min(650,sh-100)}");self.root.minsize(800,480)
  self.root.attributes("-fullscreen",False)
  self.stage=tk.Canvas(self.root,bg=BG,highlightthickness=0);self.stage.pack(fill="both",expand=True)
  self.wallpaper=ROOT/"wallpaper.jpg";self.wall_image=None;self.resize_job=None;self.mouse_key=None
  self.stage.bind("<Configure>",self.schedule_layout)
  self.actions={}
  self.stage.bind("<ButtonPress-1>",self.canvas_press)
  self.stage.bind("<ButtonRelease-1>",self.canvas_release)
  self.stage.bind("<Motion>",self.canvas_hover)
  self.stage.bind("<Leave>",self.clear_hover)
  self.root.after_idle(self.layout)
  self.root.bind("<KeyPress>",self.keyboard);self.root.bind("<KeyRelease>",self.keyboard_release);self.root.bind("<FocusOut>",self.focus_lost);self.root.after(30,self.poll)
  if self.ip.get().strip():
   self.status.set("Conectando automáticamente...")
   self.root.after(350,self.auto_connect)
 def choose_wallpaper(self):
  path=filedialog.askopenfilename(parent=self.root,filetypes=[("Imágenes","*.jpg *.jpeg *.png *.webp")])
  if not path:return
  try:
   with Image.open(path) as im:
    im.convert("RGB").save(self.wallpaper,quality=92)
   self.layout()
  except (OSError,ValueError):messagebox.showerror("Fondo","No se pudo abrir la imagen.")
 def schedule_layout(self,event=None):
  if self.resize_job:self.root.after_cancel(self.resize_job)
  self.resize_job=self.root.after(45,self.layout)
 def layout(self,event=None):
  self.resize_job=None
  w=self.stage.winfo_width();h=self.stage.winfo_height()
  if w<2 or h<2:return
  c=self.stage;c.delete("all");self.skin_images=[];self.hover_tag=None
  self.scale=min(w/1200,h/700);self.ox=(w-1200*self.scale)/2;self.oy=(h-700*self.scale)/2
  pic=Image.new("RGB",(w,h),BG)
  if self.wallpaper.is_file():
   try:
    with Image.open(self.wallpaper) as im:
     pic=ImageOps.fit(im.convert("RGB"),(w,h))
     pic=ImageEnhance.Brightness(pic).enhance(.75)
     pic=ImageEnhance.Color(pic).enhance(.15)
    self.wall_image=ImageTk.PhotoImage(pic);c.create_image(0,0,image=self.wall_image,anchor="nw")
   except (OSError,ValueError):pass
  blurred=pic.filter(ImageFilter.GaussianBlur(12))
  def pos(x,y):return self.ox+x*self.scale,self.oy+y*self.scale
  self.pos=pos
  def xy(x,y,x2,y2):return (*pos(x,y),*pos(x2,y2))
  self.xy=xy
  def text(x,y,value,size=15,color="#e9edf4",anchor="w",bold=False,tag=()):
   return c.create_text(*pos(x,y),text=value,fill=color,anchor=anchor,font=("Segoe UI",-max(10,round(size*self.scale)),"bold" if bold else "normal"),tags=tag)
  self.draw_text=text
  def line(points,color="#47505d",width=1,tag=()):
   c.create_line(*[v for x,y in points for v in pos(x,y)],fill=color,width=max(1,round(width*self.scale)),tags=tag)
  self.draw_line=line
  def picture(im,x,y,tag=()):
   image=ImageTk.PhotoImage(im);self.skin_images.append(image)
   return c.create_image(*pos(x,y),anchor="nw",image=image,tags=tag)
  def rect(x,y,x2,y2,fill="#191c23",outline="#59616f",r=13,tag=()):
   left,top=pos(x,y);right,bottom=pos(x2,y2)
   patch=blurred.crop((round(left),round(top),round(right),round(bottom))).convert("RGBA")
   patch=Image.blend(patch,Image.new("RGBA",patch.size,(25,25,25,255)),.38)
   mask=Image.new("L",patch.size,0)
   ImageDraw.Draw(mask).rounded_rectangle((0,0,patch.width-1,patch.height-1),radius=max(2,round(r*self.scale)),fill=255)
   patch.putalpha(mask)
   ImageDraw.Draw(patch).rounded_rectangle((0,0,patch.width-1,patch.height-1),radius=max(2,round(r*self.scale)),outline=(180,180,180,160),width=1)
   picture(patch,x,y,tag)
  self.actions={};self.hitboxes=[];self.dial_tags={};self.button_bounds={}
  def button(x,y,x2,y2,label,action=None,key=None,accent=False):
   tag="action"+str(len(self.actions));self.actions[tag]=(action,key)
   self.button_bounds[tag]=(x,y,x2,y2)
   rect(x,y,x2,y2,"#29333c" if accent else "#22252e","#8be8f0" if accent else "#656978",12,tag)
   label_id=text((x+x2)/2,(y+y2)/2,label,16 if len(label)>4 else 23,"#f5f6fb","center",True,tag)
   return tag,label_id
  rect(12,12,1188,62,r=12)
  text(28,37,"Kalley Remote PC",25,"#eeeeee","w",True)
  button(925,18,1050,56,"Cambiar fondo",action=self.choose_wallpaper)
  button(1060,18,1180,56,"Configurar",action=self.show_settings)
  rect(18,78,340,162,r=12)
  text(30,92,"Reporte",14,bold=True)
  text(245,92,"Conexión",12)
  self.dot=c.create_text(*pos(320,92),text="✗",fill="#ef4444",font=("Segoe UI Symbol",14,"bold"))
  self.state_item=c.create_text(*pos(30,119),text="",anchor="w",fill="#eeeeee",font=("Segoe UI",max(9,round(12*self.scale))))
  self.log_item=c.create_text(*pos(30,141),text="",anchor="w",fill="#dddddd",font=("Segoe UI",max(9,round(12*self.scale))))
  self.ip_item=c.create_text(*pos(0,0),state="hidden")
  self.dial_geometry=(0,0,-1)
  rows=[[("⏻","Encender"),("⌂","Inicio"),("↶","Atrás")],[None,("▲","Arriba"),None],[("◀","Izquierda"),("●","OK"),("▶","Derecha")],[None,("▼","Abajo"),None],[("−","Vol -"),("Mute","Silencio"),("+","Vol +")],[("⏯","Play/Pausa"),("▣","Entradas"),("⚙","Ajustes")]]
  for i,row in enumerate(rows):
   for j,item in enumerate(row):
    if item:
     label,key=item;x=490+j*74;y=365+i*48
     button(x,y,x+66,y+40,label,key=key)
  self.voice_button_tag,self.voice_button_label=button(730,365,796,405,"🎙",action=self.toggle_voice)
  rect(475,658,725,686,r=8)
  text(600,672,"Flechas · Enter · Backspace · Home · + / −",11,"#eeeeee","center")
  self.refresh_status()
 def action_at(self,event):
  if not hasattr(self,"dial_geometry"):return None
  x=(event.x-self.ox)/self.scale;y=(event.y-self.oy)/self.scale
  cx,cy,r=self.dial_geometry;dx=x-cx;dy=y-cy;dist=math.hypot(dx,dy)
  if dist<=r:
   if dist<=r*.41:return self.dial_tags["OK"]
   if abs(dx)>abs(dy):return self.dial_tags["Derecha" if dx>0 else "Izquierda"]
   return self.dial_tags["Abajo" if dy>0 else "Arriba"]
  for tag,(x1,y1,x2,y2) in self.button_bounds.items():
   if x1<=x<=x2 and y1<=y<=y2:return tag
  return None
 def canvas_hover(self,event):
  tag=self.action_at(event);self.stage.configure(cursor="hand2" if tag else "")
  if tag==self.hover_tag:return
  self.stage.delete("hover");self.hover_tag=tag
  if tag in self.button_bounds:
   x,y,x2,y2=self.button_bounds[tag]
   self.stage.create_rectangle(*self.xy(x+4,y+4,x2-4,y2-4),outline="#cccccc",width=1,tags="hover")
  elif tag in self.dial_tags.values():
   cx,cy,r=self.dial_geometry
   self.stage.create_oval(*self.xy(cx-r+3,cy-r+3,cx+r-3,cy+r-3),outline="#cccccc",width=1,tags="hover")
 def clear_hover(self,event=None):
  self.stage.delete("hover");self.hover_tag=None;self.stage.configure(cursor="")
 def canvas_press(self,event):
  self.stage.focus_set()
  tag=self.action_at(event)
  if not tag:return
  fn,key=self.actions[tag]
  if key:
   # Los botones de pantalla envían una pulsación corta; las teclas físicas
   # conservan la repetición al mantenerlas presionadas.
   self.remote.run(self.remote.key(key,"SHORT"))
  elif fn:fn()
 def canvas_release(self,event):
  if self.mouse_key:
   self.release(self.mouse_key);self.mouse_key=None
 def refresh_status(self):
  if not hasattr(self,"state_item"):return
  ready=self.remote.ready
  self.stage.itemconfigure(self.dot,text="✓" if ready else "✗",fill="#22c55e" if ready else "#ef4444")
  self.stage.itemconfigure(self.state_item,text=self.lines[-2][:43] if len(self.lines)>1 else "")
  self.stage.itemconfigure(self.log_item,text=self.lines[-1][:43] if self.lines else "")
 def auto_connect(self):
  try:host=str(ipaddress.ip_address(self.ip.get().strip()))
  except ValueError:self.status.set("IP guardada inválida: usa Configurar TV");return
  self.remote.run(self.remote.connect(host))
 def set_window_icon(self,window):
  base=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
  icon=base/"kalley.ico"
  if icon.is_file():
   try:
    if sys.platform == "win32":window.iconbitmap(str(icon))
    else:
     with Image.open(icon) as im:window._kalley_icon=ImageTk.PhotoImage(im.convert("RGBA"),master=window)
     window.iconphoto(True,window._kalley_icon)
   except (tk.TclError,OSError,ValueError):pass
 def toggle_voice(self):
  if self.remote.voice_active or self.remote.voice_starting:
   self.remote.run(self.remote.stop_voice())
  else:
   self.remote.run(self.remote.start_voice())
 def show_settings(self):
  if hasattr(self,"settings_window") and self.settings_window.winfo_exists():
   self.settings_window.lift();self.settings_window.focus_force();return
  win=tk.Toplevel(self.root);self.set_window_icon(win);self.settings_window=win
  win.title("Configurar Google TV");win.geometry("430x310");win.configure(bg=BG);win.resizable(False,False)
  self.label(win,"CONFIGURAR GOOGLE TV",17,CYAN).pack(pady=(15,10))
  panel=tk.Frame(win,bg=PANEL,padx=12,pady=12);panel.pack(fill="x",padx=15)
  self.label(panel,"IP de Google TV",11).pack(anchor="w")
  try:devices=json.loads((ROOT/"devices.json").read_text())
  except (OSError,ValueError):devices=[]
  if not isinstance(devices,list):devices=[]
  self.device_picker=ttk.Combobox(panel,textvariable=self.ip,values=devices,font=("Segoe UI",13))
  self.device_picker.pack(fill="x",pady=5)
  self.device_picker.bind("<<ComboboxSelected>>",lambda e:self.connect())
  r=tk.Frame(panel,bg=PANEL);r.pack()
  self.btn(r,"Vincular",self.pair).pack(side="left",padx=5)
  self.btn(r,"Conectar",self.connect).pack(side="left",padx=5)
  self.label(panel,"Código (6 letras o números)",11).pack(anchor="w",pady=(10,0))
  r=tk.Frame(panel,bg=PANEL);r.pack()
  tk.Entry(r,textvariable=self.code,width=16,font=("Segoe UI",13)).pack(side="left")
  self.btn(r,"Confirmar",self.confirm).pack(side="left",padx=5)
  self.label(win,"El estado de conexión aparece en la ventana principal",9).pack(pady=12)
 def label(self,parent,value,size=11,color="#f0f8ff"):
  return tk.Label(parent,text=value,bg=parent["bg"],fg=color,font=("Segoe UI",size,"bold"))
 def btn(self,parent,name,command):
  icons={"Encender":"⏻","Inicio":"⌂","Atrás":"↩","Arriba":"▲","Abajo":"▼","Izquierda":"◀","Derecha":"▶","OK":"●","Vol +":"🔊 +","Vol -":"🔉 −","Silencio":"🔇","Play/Pausa":"⏯","Entradas":"▣","Ajustes":"⚙","Configurar TV":"⚙ Configurar","Cambiar fondo":"Cambiar fondo"}
  shown=icons.get(name,name)
  width=64 if name in KEYS else 126;height=38;radius=12
  canvas=tk.Canvas(parent,width=width,height=height,bg=parent["bg"],highlightthickness=0,bd=0,cursor="hand2")
  special=name in ("OK","Vincular","Confirmar")
  def paint(hover=False):
   canvas.delete("all")
   fill="#444444" if special or hover else PANEL
   outline=PINK if not hover else "#bbbbbb"
   r=radius;w=width;h=height
   # Esquinas redondeadas reales con contorno y fondo
   for x,y in ((r,r),(w-r,r),(r,h-r),(w-r,h-r)):
    canvas.create_oval(x-r,y-r,x+r,y+r,fill=outline,outline=outline)
   canvas.create_rectangle(r,0,w-r,h,fill=outline,outline=outline)
   canvas.create_rectangle(0,r,w,h-r,fill=outline,outline=outline)
   inset=2;ri=r-inset
   for x,y in ((r,r),(w-r,r),(r,h-r),(w-r,h-r)):
    canvas.create_oval(x-ri,y-ri,x+ri,y+ri,fill=fill,outline=fill)
   canvas.create_rectangle(r,inset,w-r,h-inset,fill=fill,outline=fill)
   canvas.create_rectangle(inset,r,w-inset,h-r,fill=fill,outline=fill)
   canvas.create_text(w/2,h/2,text=shown,fill="#f0f2f0",font=("Segoe UI Symbol",15 if name in KEYS else 10,"bold"))
  paint()
  canvas.bind("<Enter>",lambda e:paint(True))
  canvas.bind("<Leave>",lambda e:paint(False))
  if name in KEYS:
   canvas.bind("<Button-1>",lambda e:(canvas.focus_set(),self.press(name,"mouse:"+name)))
   canvas.bind("<ButtonRelease-1>",lambda e:self.release("mouse:"+name))
  else:canvas.bind("<Button-1>",lambda e:command())
  return canvas
 def host(self):
  try:
   ip=str(ipaddress.ip_address(self.ip.get().strip()));(ROOT/"settings.json").write_text(json.dumps({"ip":ip}));return ip
  except ValueError:messagebox.showerror("IP","Introduce una dirección IP válida")
 def pair(self):
  h=self.host()
  if h:self.remote.run(self.remote.pair(h))
 def connect(self):
  h=self.host()
  if h:self.remote.run(self.remote.connect(h))
 def confirm(self):
  c=self.code.get().strip().upper()
  if len(c)!=6 or not c.isalnum():messagebox.showerror("Código","Introduce los 6 caracteres (letras y números)");return
  self.remote.run(self.remote.finish(c))
 def keyboard(self,event):
  if isinstance(event.widget,(tk.Entry,ttk.Entry,ttk.Combobox)):return
  mapping={"Up":"Arriba","Down":"Abajo","Left":"Izquierda","Right":"Derecha","Return":"OK","BackSpace":"Atrás","Home":"Inicio","F10":"Vol -","F11":"Vol +","plus":"Vol +","KP_Add":"Vol +","minus":"Vol -","KP_Subtract":"Vol -"}
  if event.keysym in mapping:self.press(mapping[event.keysym],event.keycode)
  elif event.char=="+":self.press("Vol +",event.keycode)
  elif event.char and event.char.isprintable() and not (event.state & 0x4):self.remote.run(self.remote.type_character(event.char))
 def press(self,name,source):
  job=self.release_jobs.pop(source,None)
  if job:self.root.after_cancel(job)
  if source in self.down:return
  self.down[source]=name
  self.remote.run(self.remote.key(name,"START_LONG"))
 def release(self,source):
  self.release_jobs.pop(source,None)
  name=self.down.pop(source,None)
  if name and name not in self.down.values():self.remote.run(self.remote.key(name,"END_LONG"))
 def keyboard_release(self,event):
  if event.keycode in self.down and event.keycode not in self.release_jobs:
   self.release_jobs[event.keycode]=self.root.after(20,lambda:self.release(event.keycode))
 def focus_lost(self,event):
  self.root.after_idle(self.release_if_unfocused)
 def release_if_unfocused(self):
  if self.root.focus_get() is None:
   for source in list(self.down):
    job=self.release_jobs.pop(source,None)
    if job:self.root.after_cancel(job)
    self.release(source)
 def poll(self):
  while not self.events.empty():
   msg=" ".join(str(self.events.get_nowait()).split())
   if not self.lines or self.lines[-1]!=msg[:65]:self.lines=(self.lines+[msg[:65]])[-2:]
   self.status.set("\n".join(self.lines))
  ready=self.remote.ready
  self.connection.set("✓" if ready else "✗")
  if hasattr(self,"voice_button_label"):
   self.stage.itemconfigure(self.voice_button_label,text="🎙")
  self.refresh_status()
  self.root.after(30,self.poll)
if __name__=="__main__":
 App().root.mainloop()
