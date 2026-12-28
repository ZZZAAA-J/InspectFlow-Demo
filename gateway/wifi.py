import ipaddress, socket, time
import tkinter as tk
from tkinter import messagebox
import serial

def hotspot_ready():
    return '192.168.137.1' in socket.gethostbyname_ex(socket.gethostname())[2]

def hotspot_name():
    import subprocess,base64
    cmd="$null=[Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime];$null=[Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime];$profile=[Windows.Networking.Connectivity.NetworkInformation]::GetInternetConnectionProfile();$tm=[Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]::CreateFromConnectionProfile($profile);$ap=$tm.GetCurrentAccessPointConfiguration();[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($ap.Ssid))"
    raw=subprocess.check_output(['powershell.exe','-NoProfile','-Command',cmd],creationflags=subprocess.CREATE_NO_WINDOW,timeout=12)
    return base64.b64decode(raw.strip(),validate=True).decode()

def prompt():
    w=tk.Tk()
    w.title("InspectFlow · ESP32-S3 配网")
    w.attributes('-topmost',True)
    w.geometry('450x260')
    tk.Label(w,text='请输入 Windows 移动热点信息（不是校园网账号）').pack(pady=12)
    tk.Label(w,text='热点名称').pack()
    name=tk.Entry(w,width=38)
    name.insert(0,hotspot_name())
    name.pack()
    tk.Label(w,text='热点密码（仅通过白色 UART 线发到板上，不保存）').pack(pady=5)
    password=tk.Entry(w,show='*',width=38)
    password.pack()
    data=[]
    def submit(*args):
        a,b=name.get().encode(),password.get().encode()
        if not 1<=len(a)<=32 or not 8<=len(b)<=63:
            messagebox.showwarning("请检查","热点名 1–32 字节，密码 8–63 字节。",parent=w)
            return
        if not hotspot_ready() and not messagebox.askyesno("Check hotspot","未检测到之前的热点地址 192.168.137.1。请先打开移动热点，再点击否返回重试。若确认热点已开启且地址已变，点击是继续。",parent=w):
            return
        data.extend([a,b])
        w.destroy()
    tk.Button(w,text="连接开发板",command=submit).pack(pady=12)
    w.bind('<Return>',submit)
    password.focus_set()
    w.mainloop()
    if not data:raise SystemExit('Cancelled')
    return data

def wait_line(port,prefix,timeout):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        msg=port.readline().strip()
        if msg.startswith(prefix):return msg
        if msg.startswith(b'OFFLINE '):print(msg[:16],flush=True)
        if msg.startswith((b'ERR ',b'WIFI FAILED',b'Guru Meditation',b'abort()')):
            raise RuntimeError('Board failed: '+repr(msg[:30]))
    raise TimeoutError(prefix)

def connect(key):
    name,password=prompt()
    with serial.Serial("COM8",115200,timeout=.4,write_timeout=3) as s:
        s.dtr=False
        s.rts=True
        time.sleep(.2)
        s.reset_input_buffer()
        s.rts=False
        wait_line(s,b'InspectFlow Edge V11 READY',9)
        s.write(f'NET {len(name)} {len(password)} '.encode()+key+b'\n')
        wait_line(s,b'CREDENTIALS',4)
        s.write(name+password)
        del name,password
        _,addr,gw=wait_line(s,b'LISTEN ',50).decode().split()
        if gw not in socket.gethostbyname_ex(socket.gethostname())[2] or not ipaddress.ip_address(addr).is_private:
            raise RuntimeError("Hotspot gateway does not match PC")
        print('Board',addr,'Hotspot',gw,flush=True)
        return addr,gw
