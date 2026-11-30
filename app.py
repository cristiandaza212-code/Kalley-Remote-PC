import asyncio, ipaddress, json, os, queue, threading, sys, tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk, filedialog
from PIL import Image, ImageTk, ImageOps, ImageEnhance
import shutil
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
  self.root.geometry("900x560");self.root.minsize(740,480)
  self.root.attributes("-fullscreen",False)
  self.stage=tk.Canvas(self.root,bg=BG,highlightthickness=0);self.stage.pack(fill="both",expand=True)
  self.wallpaper=ROOT/"wallpaper.jpg";self.wall_image=None
  self.stage.bind("<Configure>",self.layout)
  self.header=tk.Frame(self.stage,bg=BG)
  self.label(self.header,"Kalley Remote PC",19,CYAN).pack(side="left",padx=10)
  self.btn(self.header,"Configurar TV",self.show_settings).pack(side="right",padx=4)
  self.btn(self.header,"Cambiar fondo",self.choose_wallpaper).pack(side="right",padx=4)
  self.report=tk.Frame(self.stage,bg=BG,padx=10,pady=8)
  self.indicator=tk.Label(self.report,textvariable=self.connection,bg=BG,fg="#ef4444",font=("Segoe UI Symbol",14,"bold"));self.indicator.pack(side="left")
  tk.Label(self.report,textvariable=self.status,bg=BG,fg=CYAN,justify="left",font=("Segoe UI",10),wraplength=200).pack(side="left",padx=6)
  self.grid=tk.Frame(self.stage,bg=BG)
  rows=[["Encender","Inicio","Atrás"],["","Arriba",""],["Izquierda","OK","Derecha"],["","Abajo",""],["Vol -","Silencio","Vol +"],["Play/Pausa","Entradas","Ajustes"]]
  for i,row in enumerate(rows):
   for j,name in enumerate(row):
    if name:self.btn(self.grid,name,lambda n=name:self.remote.run(self.remote.key(n))).grid(row=i,column=j,padx=4,pady=4)
  self.hint=self.label(self.stage,"Flechas · Enter · Backspace · Home · + / −",10,CYAN)
  self.header_id=self.stage.create_window(0,0,window=self.header,anchor="nw")
  self.report_id=self.stage.create_window(0,0,window=self.report,anchor="nw")
  self.grid_id=self.stage.create_window(0,0,window=self.grid,anchor="s")
  self.hint_id=self.stage.create_window(0,0,window=self.hint,anchor="s")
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
 def layout(self,event=None):
  w=self.stage.winfo_width();h=self.stage.winfo_height()
  if w<2 or h<2:return
  self.stage.delete("wall")
  if self.wallpaper.is_file():
   try:
    with Image.open(self.wallpaper) as im:
     pic=ImageOps.fit(im.convert("RGB"),(w,h))
     pic=ImageEnhance.Brightness(pic).enhance(.78)
    self.wall_image=ImageTk.PhotoImage(pic)
    self.stage.create_image(0,0,image=self.wall_image,anchor="nw",tags="wall")
    self.stage.tag_lower("wall")
   except OSError:pass
  self.stage.coords(self.header_id,12,12);self.stage.itemconfigure(self.header_id,width=w-24)
  self.stage.coords(self.report_id,12,75)
  self.stage.coords(self.grid_id,w/2,h-42)
  self.stage.coords(self.hint_id,w/2,h-8)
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
  self.indicator.configure(fg="#22c55e" if ready else "#ef4444")
  self.root.after(30,self.poll)
if __name__=="__main__":
 App().root.mainloop()
