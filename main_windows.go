//go:build windows
package main

import (
 "embed"
 "errors"
 "fmt"
 "net/url"
 "os"
 "path/filepath"
 "runtime"
 "strings"
 "sync/atomic"
 "unsafe"
 "encoding/json"
 "golang.org/x/sys/windows"
 webview2 "github.com/jchv/go-webview2"
)

//go:embed index.html
var assets embed.FS
var user32=windows.NewLazySystemDLL("user32.dll")
var shell32=windows.NewLazySystemDLL("shell32.dll")
var comdlg32=windows.NewLazySystemDLL("comdlg32.dll")
var msgbox=user32.NewProc("MessageBoxW")
func u16(s string)*uint16 { p,_:=windows.UTF16PtrFromString(s);return p }
func alert(s string){msgbox.Call(0,uintptr(unsafe.Pointer(u16(s))),uintptr(unsafe.Pointer(u16("墨夜指挥台"))),0x10)}
func blob(b []byte)windows.DataBlob{if len(b)==0{return windows.DataBlob{}};return windows.DataBlob{Size:uint32(len(b)),Data:&b[0]}}
func crypt(data []byte,protect bool)([]byte,error){
 if len(data)==0{return nil,errors.New("empty data")}
 in:=blob(data);var out windows.DataBlob;var err error
 if protect {err=windows.CryptProtectData(&in,nil,nil,0,nil,1,&out)}else{err=windows.CryptUnprotectData(&in,nil,nil,0,nil,1,&out)}
 if err!=nil{return nil,err};defer windows.LocalFree(windows.Handle(uintptr(unsafe.Pointer(out.Data))))
 return append([]byte(nil),unsafe.Slice(out.Data,int(out.Size))...),nil
}
type openFileName struct {
 StructSize uint32
 Owner uintptr
 Instance uintptr
 Filter *uint16
 CustomFilter *uint16
 MaxCustomFilter uint32
 FilterIndex uint32
 File *uint16
 MaxFile uint32
 FileTitle *uint16
 MaxFileTitle uint32
 InitialDir *uint16
 Title *uint16
 Flags uint32
 FileOffset uint16
 FileExtension uint16
 DefExt *uint16
 CustData uintptr
 Hook uintptr
 TemplateName *uint16
 Reserved uintptr
 Reserved2 uint32
 FlagsEx uint32
}
func fileDialog(owner uintptr,save bool,filename string)(string,error){
 buffer:=make([]uint16,32768);if save{v,_:=windows.UTF16FromString(filename);copy(buffer,v)}
 // Windows filters are double-NUL-delimited, not C strings.
 filter:=[]uint16{'J','S','O','N',0,'*','.','j','s','o','n',0,0}
 o:=openFileName{Owner:owner,Filter:&filter[0],FilterIndex:1,File:&buffer[0],MaxFile:uint32(len(buffer)),Title:u16("选择 JSON 备份"),Flags:0x00080000|0x00000800|0x00000008,DefExt:u16("json")}
 o.StructSize=uint32(unsafe.Sizeof(o));fn:=comdlg32.NewProc("GetOpenFileNameW")
 if save{o.Flags|=0x00000002;fn=comdlg32.NewProc("GetSaveFileNameW");o.Title=u16("保存任务备份")}else{o.Flags|=0x00001000}
 r,_,_:=fn.Call(uintptr(unsafe.Pointer(&o)));runtime.KeepAlive(filter);runtime.KeepAlive(buffer)
 if r==0{return "",nil};return windows.UTF16ToString(buffer),nil
}
func setToken(path,token string)error{
 if !strings.HasPrefix(token,"github_pat_")||len(token)>1000{return errors.New("invalid token format")}
 enc,err:=crypt([]byte(token),true);if err!=nil{return errors.New("Windows encrypted storage unavailable")}
 f,err:=os.CreateTemp(filepath.Dir(path),"credentials-*.tmp");if err!=nil{return errors.New("Cannot create encrypted credential")}
 tmp:=f.Name();defer os.Remove(tmp)
 if _,err=f.Write(enc);err!=nil{f.Close();return err};if err=f.Sync();err!=nil{f.Close();return err};if err=f.Close();err!=nil{return err}
 if err=os.Rename(tmp,path);err!=nil{return err}
 check,err:=getToken(path);if err!=nil||check!=token{return errors.New("Encrypted credential verification failed")};return nil
}
func getToken(path string)(string,error){
 b,err:=os.ReadFile(path);if os.IsNotExist(err){return "",nil};if err!=nil||len(b)>32768{return "",errors.New("Cannot read encrypted credential")}
 plain,err:=crypt(b,false);if err!=nil{return "",errors.New("Cannot decrypt Windows credential")};t:=string(plain);if !strings.HasPrefix(t,"github_pat_"){return "",errors.New("Invalid saved credential")};return t,nil
}
func defaultBrowser(raw string)error{
 u,err:=url.Parse(raw);if err!=nil||u.Hostname()==""||(u.Scheme!="https"&&u.Scheme!="http")||u.User!=nil{return errors.New("Invalid web link")}
 r,_,_:=shell32.NewProc("ShellExecuteW").Call(0,uintptr(unsafe.Pointer(u16("open"))),uintptr(unsafe.Pointer(u16(u.String()))),0,0,1)
 if r<=32{return errors.New("Unable to open default browser")};return nil
}
// PerMonitorV2 is also embedded in the executable manifest.
var dwm=windows.NewLazySystemDLL("dwmapi.dll")
var pendingState int32
var previousWndProc uintptr
var resizeDpiProc uintptr
type winRect struct {Left,Top,Right,Bottom int32}
func setProcessAppearance(){
 user32.NewProc("SetProcessDpiAwarenessContext").Call(^uintptr(3)) // -4 PER_MONITOR_AWARE_V2; manifest may already have set it.
 shell32.NewProc("SetCurrentProcessExplicitAppUserModelID").Call(uintptr(unsafe.Pointer(u16("Moye.TaskDesk.Community"))))
}
func dpiForSystem()uint32{
 fn:=user32.NewProc("GetDpiForSystem");if fn.Find()!=nil{return 96};r,_,_:=fn.Call();if r<96||r>480{return 96};return uint32(r)
}
func scaled(v,dpi uint32)uint32{return (v*dpi+48)/96}
func setDwmColor(hwnd uintptr,attr uint32,color uint32)bool{
 fn:=dwm.NewProc("DwmSetWindowAttribute");if fn.Find()!=nil{return false};r,_,_:=fn.Call(hwnd,uintptr(attr),uintptr(unsafe.Pointer(&color)),4);return int32(r)==0
}
func styledFrame(hwnd uintptr){
 // Colors are Win32 COLORREF 0x00BBGGRR, aligned with the MOYE canvas.
 if !setDwmColor(hwnd,20,1){setDwmColor(hwnd,19,1)}
 setDwmColor(hwnd,35,0x00201915) // dark caption, Windows 11
 setDwmColor(hwnd,36,0x00F2EAF5) // caption text
 setDwmColor(hwnd,34,0x004B3C37) // subtle frame border
 user32.NewProc("SetWindowPos").Call(hwnd,0,0,0,0,0,0x0020|0x0010|0x0004|0x0002|0x0001)
}
func setAppIcons(hwnd uintptr,dpi uint32){
 var h windows.Handle;_ = windows.GetModuleHandleEx(0,nil,&h)
 load:=user32.NewProc("LoadImageW");send:=user32.NewProc("SendMessageW")
 for _,spec:=range []struct{which uintptr;size uint32}{{0,16},{1,32}}{
  sz:=scaled(spec.size,dpi);icon,_,_:=load.Call(uintptr(h),1,1,uintptr(sz),uintptr(sz),0x8000)
  if icon!=0{send.Call(hwnd,0x0080,spec.which,icon)}
 }
}
func setDpiResize(hwnd uintptr){
 set:=user32.NewProc("SetWindowLongPtrW");call:=user32.NewProc("CallWindowProcW")
 resizeDpiProc=windows.NewCallback(func(h,msg,wp,lp uintptr)uintptr{
  if msg==0x0010 { // WM_CLOSE: warn when edits have not been confirmed by GitHub.
   state:=atomic.LoadInt32(&pendingState)
   if state>0{
    question:="还有修改未同步至 GitHub。已存本机的修改将保留，下次连接后可同步。仍要退出吗？"
    if state==2{question="本机保存失败，修改可能丢失，请先导出备份。确定仍要退出吗？"}
    ret,_,_:=msgbox.Call(h,uintptr(unsafe.Pointer(u16(question))),uintptr(unsafe.Pointer(u16("墨夜指挥台 · 未同步提醒"))),0x4|0x30|0x100)
    if ret!=6{return 0}
   }
  }
  if msg==0x02E0 && lp!=0 { // WM_DPICHANGED: use Windows' suggested physical-pixel rectangle.
   r:=(*winRect)(unsafe.Pointer(lp))
   user32.NewProc("SetWindowPos").Call(h,0,uintptr(int64(r.Left)),uintptr(int64(r.Top)),uintptr(int64(r.Right-r.Left)),uintptr(int64(r.Bottom-r.Top)),0x0010|0x0004)
   setAppIcons(h,uint32(wp&0xffff));styledFrame(h)
   return 0
  }
  result,_,_:=call.Call(previousWndProc,h,msg,wp,lp);return result
 })
 previousWndProc,_,_=set.Call(hwnd,^uintptr(3),resizeDpiProc)
}
func appMain()error{
 runtime.LockOSThread();setProcessAppearance()
 base,err:=os.UserConfigDir();if err!=nil{return err}
 base=filepath.Join(base,"MoyeTaskDeskCommunity");if err=os.MkdirAll(base,0700);err!=nil{return err}
 // Stable local origin and WebView2 profile preserve data across updates.
 html:=filepath.Join(base,"index.html");b,err:=assets.ReadFile("index.html");if err!=nil{return err};if err=os.WriteFile(html,b,0600);err!=nil{return err}
 cred:=filepath.Join(base,"credentials.dpapi")
 dpi:=dpiForSystem(); ww,hh:=scaled(1200,dpi),scaled(810,dpi)
 sw,_,_:=user32.NewProc("GetSystemMetrics").Call(0); sh,_,_:=user32.NewProc("GetSystemMetrics").Call(1);if sw>200&&uint32(sw)-80<ww{ww=uint32(sw)-80};if sh>200&&uint32(sh)-110<hh{hh=uint32(sh)-110}
 w:=webview2.NewWithOptions(webview2.WebViewOptions{Debug:false,AutoFocus:true,DataPath:filepath.Join(base,"WebView2"),WindowOptions:webview2.WindowOptions{Title:"墨夜指挥台 · 0.2.0",Width:uint(ww),Height:uint(hh),IconId:1,Center:true}})
 if w==nil{return errors.New("Microsoft Edge WebView2 Runtime 未安装或无法启动，请安装微软官方 WebView2 Runtime。")}
 defer w.Destroy();w.SetSize(int(scaled(720,dpi)),int(scaled(540,dpi)),webview2.HintMin)
 owner:=uintptr(w.Window()); styledFrame(owner);setAppIcons(owner,dpi);setDpiResize(owner)
 urlLocal:=(&url.URL{Scheme:"file",Path:"/"+filepath.ToSlash(html)}).String()
 binds:=[]struct{name string;fn interface{}}{
  {"deskSetPending",func(n int)error{if n<0||n>2{return errors.New("Invalid pending status")};atomic.StoreInt32(&pendingState,int32(n));return nil}},
  {"deskGetToken",func()(string,error){return getToken(cred)}},
  {"deskSaveToken",func(t string)error{return setToken(cred,t)}},
  {"deskForgetToken",func()error{err:=os.Remove(cred);if os.IsNotExist(err){return nil};return err}},
  {"deskOpenLink",defaultBrowser},
  {"deskExportJson",func(raw,name string)(bool,error){if len(raw)>5<<20||!json.Valid([]byte(raw)){return false,errors.New("Invalid or oversized JSON")};p,err:=fileDialog(owner,true,filepath.Base(name));if err!=nil||p==""{return false,err};if err=os.WriteFile(p,[]byte(raw),0600);err!=nil{return false,err};return true,nil}},
  {"deskImportJson",func()(string,error){p,err:=fileDialog(owner,false,"");if err!=nil||p==""{return "",err};i,err:=os.Stat(p);if err!=nil{return "",err};if i.Size()>5<<20{return "",errors.New("File exceeds 5 MB")};b,err:=os.ReadFile(p);return string(b),err}},
 }
 for _,b:=range binds {if err=w.Bind(b.name,b.fn);err!=nil{return err}}
 expected,_:=json.Marshal(urlLocal)
 w.Init(fmt.Sprintf(`if(decodeURI(location.href).toLowerCase()===decodeURI(%s).toLowerCase()){ window.NativeDesk=Object.freeze({windows:true,setPending:n=>deskSetPending(n).catch(()=>{}),getToken:()=>deskGetToken(),saveToken:t=>deskSaveToken(t),forgetToken:()=>deskForgetToken(),openLink:u=>deskOpenLink(u).catch(()=>showToast('无法打开链接')),exportJson:(r,n)=>deskExportJson(r,n),importJson:()=>deskImportJson().then(r=>{if(r)importRaw(r)}).catch(()=>showToast('读取备份失败或超过 5 MB'))}); }`,expected))
 w.Navigate(urlLocal);w.Run();return nil
}
func main(){if err:=appMain();err!=nil{alert(err.Error())}}
