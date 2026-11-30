import asyncio, ipaddress, json, os, queue, threading, sys, tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk, filedialog
from PIL import Image, ImageTk, ImageOps, ImageEnhance
import math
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

BG="#14151a"; PANEL="#25262d"; CYAN="#bceef1"; PINK="#76828e"
KEYS={"Arriba":"KEYCODE_DPAD_UP","Abajo":"KEYCODE_DPAD_DOWN","Izquierda":"KEYCODE_DPAD_LEFT","Derecha":"KEYCODE_DPAD_RIGHT","OK":"KEYCODE_DPAD_CENTER","Inicio":"KEYCODE_HOME","Atrás":"KEYCODE_BACK","Vol +":"KEYCODE_VOLUME_UP","Vol -":"KEYCODE_VOLUME_DOWN","Silencio":"KEYCODE_VOLUME_MUTE","Encender":"KEYCODE_POWER","Play/Pausa":"KEYCODE_MEDIA_PLAY_PAUSE","Entradas":"KEYCODE_TV_INPUT","Ajustes":"KEYCODE_SETTINGS"}
class Remote:
 def __init__(self,notify):
  self.notify=notify;self.loop=asyncio.new_event_loop();self.tv=None;self.host=None;self.ready=False;self.held=set()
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
   self.tv=AndroidTVRemote("Kalley Remote PC",str(ROOT/"cert.pem"),str(ROOT/"key.pem"),host,enable_ime=True);self.host=host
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
  if self.wallpaper.is_file():
   try:
    with Image.open(self.wallpaper) as im:
     pic=ImageOps.fit(im.convert("RGB"),(w,h))
     pic=ImageEnhance.Brightness(pic).enhance(.75)
     pic=ImageEnhance.Color(pic).enhance(.35)
    self.wall_image=ImageTk.PhotoImage(pic);c.create_image(0,0,image=self.wall_image,anchor="nw")
   except (OSError,ValueError):pass
  def pos(x,y):return self.ox+x*self.scale,self.oy+y*self.scale
  self.pos=pos
  def xy(x,y,x2,y2):return (*pos(x,y),*pos(x2,y2))
  self.xy=xy
  def text(x,y,value,size=15,color="#e9edf4",anchor="w",bold=False,tag=()):
   c.create_text(*pos(x,y),text=value,fill=color,anchor=anchor,font=("Segoe UI",-max(10,round(size*self.scale)),"bold" if bold else "normal"),tags=tag)
  self.draw_text=text
  def line(points,color="#47505d",width=1,tag=()):
   c.create_line(*[v for x,y in points for v in pos(x,y)],fill=color,width=max(1,round(width*self.scale)),tags=tag)
  self.draw_line=line
  def picture(im,x,y,tag=()):
   image=ImageTk.PhotoImage(im);self.skin_images.append(image)
   return c.create_image(*pos(x,y),anchor="nw",image=image,tags=tag)
  def rect(x,y,x2,y2,fill="#191c23",outline="#59616f",r=13,tag=()):
   accent=outline in ("#8be8f0","#7bdce4")
   image=glass(max(3,round((x2-x)*self.scale)),max(3,round((y2-y)*self.scale)),max(3,round(r*self.scale)),accent,bool(tag))
   picture(image,x,y,tag)
  self.actions={};self.hitboxes=[];self.dial_tags={};self.button_bounds={}
  def button(x,y,x2,y2,label,action=None,key=None,accent=False):
   tag="action"+str(len(self.actions));self.actions[tag]=(action,key)
   self.button_bounds[tag]=(x,y,x2,y2)
   rect(x,y,x2,y2,"#29333c" if accent else "#22252e","#8be8f0" if accent else "#656978",12,tag)
   text((x+x2)/2,(y+y2)/2,label,16 if len(label)>4 else 23,"#f5f6fb","center",True,tag)
  # Header with decorative circuit lines, like the reference.
  rect(18,16,1182,100,"#181a21","#4c4f60",17)
  line([(46,33),(75,33),(83,41),(83,61),(46,61),(38,53),(38,41),(46,33)],"#d8bcf0",3)
  line([(53,68),(70,68)],"#d8bcf0",3)
  text(100,43,"Kalley Remote PC",31,"#f5f3fb","w",True)
  text(102,76,"C O N T R O L   R E M O T O   /   G O O G L E   T V",12,"#bfc5d1")
  line([(19,90),(54,108),(119,108),(133,116),(270,116)],"#8cdce8",2)
  line([(800,99),(849,99),(867,84),(890,84)],"#b7a1d3",2)
  button(912,30,1040,75,"Cambiar fondo",action=self.choose_wallpaper)
  button(1050,30,1165,75,"Configurar",action=self.show_settings)
  # Left connection and device panels.
  rect(22,132,278,220,"#18252b","#7bdce4",15)
  text(72,154,"Conexión",17,"#f0f4fa",bold=True)
  self.dot=c.create_oval(*xy(42,149,56,163),fill="#ef7183",outline="",tags="status")
  self.state_item=c.create_text(*pos(72,187),text="Sin conexión",anchor="w",fill="#a9c3ce",font=("Segoe UI",max(9,round(13*self.scale))),tags="status")
  rect(22,236,278,390,"#1a1d24","#696d7a",15)
  text(42,260,"▣  Dispositivo",17,bold=True);line([(42,283),(255,283)])
  text(42,303,"Google TV",14,"#c3c6d3");text(42,329,"IP",12,"#a0a6b8")
  self.ip_item=c.create_text(*pos(42,352),text=self.ip.get() or "Sin configurar",anchor="w",fill="#e2e9f6",font=("Segoe UI",max(8,round(13*self.scale))),tags="status")
  text(42,374,"Revisión cada 10 s",11,"#8bd8df")
  rect(22,406,278,594,"#1a1d24","#696d7a",15)
  text(42,430,"Accesos rápidos",16,bold=True)
  button(42,454,258,490,"Entradas",key="Entradas")
  button(42,501,258,537,"Ajustes TV",key="Ajustes")
  button(42,548,258,578,"Play / pausa",key="Play/Pausa")
  # Main remote: a real circular directional pad, no opaque square behind it.
  button(354,240,421,300,"⏻",key="Encender",accent=True)
  button(433,240,500,300,"⌂",key="Inicio")
  button(512,240,579,300,"↶",key="Atrás")
  cx,cy,r=590,444,131
  self.dial_geometry=(cx,cy,r)
  picture(dial(max(8,round(2*r*self.scale))),cx-r,cy-r,"dial")
  for key in ("Arriba","Izquierda","Abajo","Derecha","OK"):
   tag="action"+str(len(self.actions));self.actions[tag]=(None,key);self.dial_tags[key]=tag
  # Geometric chevrons remain crisp and use no emoji font.
  for key,pts in [
      ("Arriba",[(cx-12,cy-93),(cx,cy-105),(cx+12,cy-93)]),
      ("Izquierda",[(cx-93,cy-12),(cx-105,cy),(cx-93,cy+12)]),
      ("Abajo",[(cx-12,cy+93),(cx,cy+105),(cx+12,cy+93)]),
      ("Derecha",[(cx+93,cy-12),(cx+105,cy),(cx+93,cy+12)])]:
   line(pts,"#f7f9ff",4,self.dial_tags[key])
  text(cx,cy,"OK",27,"#f5fbff","center",True,self.dial_tags["OK"])
  button(344,387,451,435,"Menú",key="Ajustes")
  button(344,451,451,499,"Inicio",key="Inicio")
  button(729,387,850,435,"Backspace",key="Atrás")
  button(729,451,850,499,"Enter",key="OK",accent=True)
  # Right volume panel; only real commands, no invented slider level.
  rect(882,329,1178,488,"#1a2027","#707a87",15)
  text(904,355,"Volumen",20,bold=True);line([(905,380),(1120,380),(1137,367),(1155,367)],"#6f8c9d")
  button(903,399,976,453,"−",key="Vol -")
  button(985,399,1071,453,"Mute",key="Silencio")
  button(1080,399,1157,453,"+",key="Vol +",accent=True)
  text(1030,470,"Control directo del televisor",12,"#a9b6c8","center")
  # Footer only: no text-entry bar.
  rect(18,632,1182,686,"#181b23","#4f5665",13)
  text(40,650,"Flechas · Enter · Backspace · Home · + / −",13,"#d3e6eb")
  self.log_item=c.create_text(*pos(40,670),text="",anchor="w",fill="#a9b4c6",font=("Segoe UI",max(8,round(10*self.scale))))
  text(1160,658,"GOOGLE TV  /  LAN",12,"#8adce4","e",True)
  line([(18,620),(180,620),(202,609),(250,609)],"#a697be",2)
  line([(953,610),(1084,610),(1100,600),(1182,600)],"#83cad7",2)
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
   self.stage.create_rectangle(*self.xy(x+4,y+4,x2-4,y2-4),outline="#9cf1f6",width=1,tags="hover")
  elif tag in self.dial_tags.values():
   cx,cy,r=self.dial_geometry
   self.stage.create_oval(*self.xy(cx-r+3,cy-r+3,cx+r-3,cy+r-3),outline="#9cf1f6",width=1,tags="hover")
 def clear_hover(self,event=None):
  self.stage.delete("hover");self.hover_tag=None;self.stage.configure(cursor="")
 def canvas_press(self,event):
  self.stage.focus_set()
  tag=self.action_at(event)
  if not tag:return
  fn,key=self.actions[tag]
  if key:
   self.mouse_key="mouse:"+key;self.press(key,self.mouse_key)
  elif fn:fn()
 def canvas_release(self,event):
  if self.mouse_key:
   self.release(self.mouse_key);self.mouse_key=None
 def refresh_status(self):
  if not hasattr(self,"state_item"):return
  ready=self.remote.ready
  self.stage.itemconfigure(self.dot,fill="#70f0d7" if ready else "#ef7183")
  self.stage.itemconfigure(self.state_item,text="Conectado" if ready else "Sin conexión")
  self.stage.itemconfigure(self.ip_item,text=self.ip.get() or "Sin configurar")
  self.stage.itemconfigure(self.log_item,text=self.lines[-1] if self.lines else "")
 def auto_connect(self):
  try:host=str(ipaddress.ip_address(self.ip.get().strip()))
  except ValueError:self.status.set("IP guardada inválida: usa Configurar TV");return
  self.remote.run(self.remote.connect(host))
 def set_window_icon(self,window):
  base=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
  icon=base/"kalley.ico"
  if icon.is_file():
   try:window.iconbitmap(str(icon))
   except tk.TclError:pass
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
   fill="#30464d" if special or hover else PANEL
   outline=PINK if not hover else "#83dce5"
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
   self.lines=(self.lines+[msg[:65]])[-2:]
   self.status.set("\n".join(self.lines))
  ready=self.remote.ready
  self.connection.set("✓" if ready else "✗")
  self.refresh_status()
  self.root.after(30,self.poll)
if __name__=="__main__":
 App().root.mainloop()
