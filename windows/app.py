from reverse import *
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt,QThread,Signal,QSize,QTimer
from PySide6.QtGui import QIcon,QPixmap,QImage,QFont,QColor,QPainter,QPen,QLinearGradient,QBrush
import sys,csv,random,datetime,threading

BASE = Path(__file__).resolve().parent
ASSET = (BASE if getattr(sys, 'frozen', False) else BASE.parent) / 'assets'
MODES=[{'高画质   ·   Q65':65,'精细   ·   Q75':75,'均衡   ·   Q50':50,'严格无损   ·   RGB':-1},
       {'高画质   ·   Q95':95,'精细   ·   Q100':100,'均衡   ·   Q88':88}]
STYLE="""
QWidget {color:#19254a;font:14px "Microsoft YaHei UI";}
QWidget#root{background:#f2f5fb}
QFrame#card,QFrame#nav{background:white;border:1px solid #e1e7f2;border-radius:17px}
QFrame#nav{border-radius:0}
QLabel#brand{font-size:24px;font-weight:700}
QLabel#title{font-size:18px;font-weight:700}
QLabel#muted{color:#65748e;font-size:13px}
QLabel#hint{color:#3561a3;background:#eff5ff;border-radius:10px;padding:11px;font-size:13px}
QLabel#badge{background:#e1f8f2;color:#087562;border-radius:12px;padding:5px 12px;font-size:12px;font-weight:600}
QPushButton,QLineEdit,QComboBox{border:1px solid #dce3f0;border-radius:9px;background:white;min-height:36px;padding:0 12px}
QPushButton{font-weight:600;color:#37466b}
QPushButton:hover{background:#f0f4ff;border-color:#a6b4ec;color:#364ed7}
QPushButton:pressed{background:#dce6ff}
QPushButton#primary{background:#4056de;color:white;border:none;min-height:44px;font-size:15px}
QPushButton#primary:hover{background:#3044c7}
QPushButton#tab{border:none;background:transparent;color:#61718b;padding:0 21px;font:600 14px "Segoe UI"}
QPushButton#tab:checked{background:#e8edff;color:#3548cf}
QPushButton:disabled,QPushButton#primary:disabled{background:#f0f3f9;color:#9aa6ba}
QLineEdit,QComboBox{background:#f8faff;padding-left:10px}
QLineEdit:focus,QComboBox:focus{border:1px solid #5369dd}
QComboBox::drop-down{border:none;width:28px}
QComboBox QAbstractItemView{background:white;selection-background-color:#e8edff;selection-color:#324bc9}
QProgressBar{height:6px;background:#e9edf6;border:none;border-radius:3px}
QProgressBar::chunk{background:#16b69d;border-radius:3px}
QTableWidget{background:white;alternate-background-color:#f8faff;border:none;selection-background-color:#e7eeff;selection-color:#223f9d;font-size:13px}
QHeaderView::section{background:#f2f5fb;border:none;color:#5d708d;padding:9px 4px;font-size:12px;font-weight:600}
QToolTip{background:white;color:#243154;padding:6px}
"""
def label(text,style=''):
    l=QLabel(text);l.setTextFormat(Qt.PlainText);l.setObjectName(style);return l
def button(text,fn,style=''):
    b=QPushButton(text);b.setObjectName(style);b.clicked.connect(fn);b.setCursor(Qt.PointingHandCursor);return b
def row(*items):
    box=QHBoxLayout();box.setSpacing(9)
    for i in items:
        if i is None:box.addStretch()
        else:box.addWidget(i)
    return box
def card(name='card',margin=22):
    f=QFrame();f.setObjectName(name)
    v=QVBoxLayout(f);v.setContentsMargins(margin,margin,margin,margin);v.setSpacing(11)
    return f,v
def pix(im):
    a=im.convert('RGB')
    return QPixmap.fromImage(QImage(a.tobytes(),a.width,a.height,a.width*3,QImage.Format_RGB888).copy())
def load_image(p):
    if p.suffix.lower() in ('.heic','.heif'):return heif.open_heif(str(p)).to_pillow()
    with Image.open(p) as im:return ImageOps.exif_transpose(im)

class Job(QThread):
    request=Signal(object)
    record=Signal(object)
    progress=Signal(int,str)
    summary=Signal(str)
    def __init__(self,args):
        super().__init__()
        self.args=args
        self.runflag=threading.Event();self.runflag.set()
        self.decision=threading.Event();self.accepted=False
        self.stop=False
    def run(self):
        src,out,bak,direction,q,cut,action=self.args
        log=None
        try:
            suffix=('.heic','.heif') if direction else ('.jpg','.jpeg')
            files=[]
            for f in src.rglob('*'):
                if self.stop:break
                if f.suffix.lower() in suffix and f.is_file() and not f.is_symlink() and src in f.resolve().parents:files.append(f)
            files.sort()
            check=heic_type if direction else classify
            convert=reverse if direction else process
            plans={}
            seen=set()
            totals=[0,0,0,0,0]
            for i,f in enumerate(files):
                self.runflag.wait()
                if self.stop:break
                self.progress.emit(int(100*i/len(files)),f'预检   {i+1} / {len(files)}   {f.name[:26]}')
                rel=f.relative_to(src)
                dst=(out/rel).with_suffix('.jpg' if direction else '.heic')
                try:
                    data=f.read_bytes()
                    kind=check(data)
                    if kind==LIVE:idx=2
                    elif kind==OTHER:idx=4
                    elif dst in seen or dst.exists() or (action!='test' and (bak/rel).exists()):idx=3
                    else:
                        if direction:
                            h=heif.open_heif(data)
                            if len(h)!=1 or h.mode!='RGB':raise ValueError('多帧或非 RGB')
                            if kind==HDR:jpeg_gain(data)
                            del h
                        else:
                            with Image.open(io.BytesIO(data)) as im:
                                if im.mode!='RGB' or im.getexif().get(274,1) not in range(1,9):raise ValueError('图像模式异常')
                                if kind==HDR:attachments(im,data,True)
                        idx=int(kind==HDR)
                        seen.add(dst)
                    msg=['可转换','可转换','实况保留','同名保留','特殊保留'][idx]
                except Exception as e:idx=4;kind='异常';msg='不支持 · '+str(e)
                totals[idx]+=1
                plans[f]=[kind,f.stat().st_size if f.exists() else 0,'','','','',msg]
            if self.stop:
                self.summary.emit('预检已停止');return
            total=sum(totals[:2])
            info=f'共 {len(files)} 张，预计可转换 {total} 张（含 HDR {totals[1]} 张）'
            if action=='scan' or not total:
                for f,r in plans.items():self.record.emit((str(f.relative_to(src)),r,None))
                self.progress.emit(100,'')
                self.summary.emit(info+f'    实况 {totals[2]}    同名 {totals[3]}    其他 {totals[4]}')
                return
            if action=='test':
                files=[f for f in files if plans[f][-1]=='可转换']
                if len(files)>6:files=random.sample(files,6)
            self.request.emit((info,totals,min(6,total) if action=='test' else total))
            self.decision.wait()
            if not self.accepted or self.stop:
                self.summary.emit('已取消，未改动文件');return
            if action!='scan' and files:
                out.mkdir(exist_ok=True,parents=True)
                log=(out/('转换报告_'+stamp()+'.csv')).open('x',encoding='utf-8-sig',newline='')
                writer=csv.writer(log)
                writer.writerow(['相对路径','质量','类型','原字节','新字节','变化率%' if direction else '节省%','PSNR','SSIM','结果'])
            n=ok=old=new=0
            for i,f in enumerate(files):
                self.runflag.wait()
                if self.stop:break
                self.progress.emit(int(i*100/len(files)),f'{i+1} / {len(files)}     {f.name[:38]}')
                rel=f.relative_to(src)
                dst=(out/rel).with_suffix('.jpg' if direction else '.heic')
                backup=bak/rel
                pair=None
                try:
                    if plans[f][-1]!='可转换':r=plans[f]
                    else:r=convert(f,dst,backup,q,cut,action=='test')
                    if r[-1] in ('已备份','试转通过'):
                        ok+=1;old+=r[1];new+=r[2]
                        pair=(backup if action=='go' else f,dst)
                except Exception as e:r=['异常','','','','','','失败 · '+str(e)]
                if direction and r[1] and r[2]:r[3]=f'{100*(r[2]/r[1]-1):+.2f}'
                if log:
                    name=str(rel)
                    writer.writerow([("'"+name if name.startswith(('=','+','-','@')) else name),q]+r)
                    log.flush()
                n+=1
                self.record.emit((str(rel),r,pair))
            msg=('已停止' if self.stop else '完成')+f'   ·   {n} 张'
            if action!='scan':
                delta=old-new
                msg+=f'    通过 {ok} 张    其余 {n-ok} 张    '+((f'总体变化率 {100*(new/old-1):+.2f}%' if old else '') if direction else ('节省' if delta>=0 else '增加')+f' {abs(delta)/1e6:.2f} MB')
            if not self.stop:self.progress.emit(100 if n else 0,'')
            self.summary.emit(msg)
        except Exception as e:self.summary.emit('任务失败 · '+str(e))
        finally:
            if log:log.close()

def stamp():return datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')

class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName('root');self.setWindowTitle('ImageShift  ·  照片转换  3.1')
        self.setAcceptDrops(True)
        self.setMinimumWidth(840)
        self.job=None;self.folder=None;self.pairs=[]
        root=QVBoxLayout(self);root.setContentsMargins(0,0,0,0);root.setSpacing(0)
        top,nav=card('nav',0);nav.setContentsMargins(26,14,26,14)
        logo=label('');logo.setPixmap(QApplication.windowIcon().pixmap(QSize(46,46),self.devicePixelRatioF()))
        self.tabs=QButtonGroup(self)
        for i,t in enumerate(('JPG   →   HEIC','HEIC   →   JPG')):
            b=button(t,lambda:None,'tab');b.setCheckable(True);self.tabs.addButton(b,i)
        self.tabs.button(0).setChecked(True)
        self.tabs.idClicked.connect(self.switch)
        nav.addLayout(row(logo,label('ImageShift','brand'),label('  照片转换   /   3.1','muted'),None,*self.tabs.buttons(),None,label('●   本地处理','badge')))
        root.addWidget(top)
        area=QHBoxLayout();area.setContentsMargins(22,20,22,22);area.setSpacing(18);root.addLayout(area,1)
        self.left,v=card();self.left.setFixedWidth(352);area.addWidget(self.left)
        v.addWidget(label('转换设置','title'))
        self.paths=[]
        for i,name in enumerate(['照片目录','输出目录','原片备份']):
            v.addWidget(label(name,'muted'))
            e=QLineEdit();e.setPlaceholderText(['选择或拖入文件夹','自动创建同级目录','校验成功后移动到这里'][i]);self.paths.append(e)
            v.addLayout(row(e,button('浏览',lambda _,i=i:self.pick(i))))
        self.paths[0].editingFinished.connect(self.autofill)
        v.addSpacing(3)
        self.mode=QComboBox();self.cut=QComboBox()
        self.cut.addItems(['不限','0%','5%','10%','20%','30%'])
        self.mode.currentIndexChanged.connect(self.threshold)
        grid=QGridLayout();grid.setHorizontalSpacing(10);grid.setVerticalSpacing(8)
        for i,(t,w) in enumerate([('图像质量',self.mode),('最低节省',self.cut)]):
            caption=label(t,'muted');grid.addWidget(caption,0,i);grid.addWidget(w,1,i)
            if i:self.cutlabel=caption
        grid.setColumnStretch(0,2);grid.setColumnStretch(1,1);v.addLayout(grid)
        self.note=label('','hint');self.note.setWordWrap(True);v.addWidget(self.note)
        v.addStretch()
        v.addLayout(row(button('扫描目录',lambda:self.start('scan')),button('抽样试转',lambda:self.start('test'))))
        self.go=button('开始转换',lambda:self.start('go'),'primary');v.addWidget(self.go)
        right,c=card();area.addWidget(right,1)
        self.count=label('0 张','badge')
        c.addLayout(row(label('照片队列','title'),self.count,None,button('提取附加数据',self.extract),button('打开结果',self.open_folder)))
        self.stack=QStackedWidget();c.addWidget(self.stack,1)
        self.empty=QWidget();blank=QVBoxLayout(self.empty);blank.addStretch()
        icon=label('');icon.setPixmap(QApplication.windowIcon().pixmap(QSize(96,96),self.devicePixelRatioF()))
        for item in (icon,label('拖入照片文件夹','title'),label('包含子目录  ·  实况照片保留原位','muted'),button('选择照片目录',lambda:self.pick(0))):
            blank.addWidget(item,0,Qt.AlignHCenter)
        blank.addStretch();self.stack.addWidget(self.empty)
        self.table=QTableWidget(0,7);self.stack.addWidget(self.table)
        t=self.table;t.setHorizontalHeaderLabels(['照片名称','类型','原 MB','新 MB','节省 %','SSIM','状态'])
        t.verticalHeader().hide();t.verticalHeader().setDefaultSectionSize(40)
        t.setAlternatingRowColors(True);t.setShowGrid(False);t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers);t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
        t.horizontalHeader().setMinimumSectionSize(48)
        for i,n in enumerate([155,54,66,66,70,70,115]):t.setColumnWidth(i,n)
        t.cellDoubleClicked.connect(self.compare)
        self.status=label('等待选择文件夹','muted');self.status.setWordWrap(True)
        self.bar=QProgressBar();self.bar.setFixedHeight(6);self.bar.setTextVisible(False);self.bar.setRange(0,100)
        c.addWidget(self.status);c.addWidget(self.bar)
        self.pause=button('暂停',self.toggle);self.stop=button('停止',self.cancel)
        c.addLayout(row(button('对比选中照片',self.compare),None,self.pause,self.stop))
        self.source='';self.switch(0);self.lock(False)
        rect=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1180,rect.width()-42),min(780,rect.height()-64))
    def switch(self,i):
        self.direction=i
        self.cutlabel.setVisible(not i);self.cut.setVisible(not i)
        self.table.horizontalHeaderItem(4).setText('变化率 %' if i else '节省 %')
        self.mode.clear();self.mode.addItems(list(MODES[i]))
        self.threshold()
        self.note.setText(('变化率为正表示文件增大。' if i else '已适配 Find X8 Ultra HDR 标记。')+'\n试转最多 6 张，原片留在原处。')
        self.go.setText('开始转换为 '+('JPG' if i else 'HEIC'))
        self.source='';self.folder=None;self.autofill();self.clear()
    def threshold(self,*_):self.cut.setCurrentIndex(0 if self.direction or self.mode.currentIndex()==3 else 3)
    def clear(self):
        self.table.setRowCount(0);self.stack.setCurrentIndex(0);self.pairs=[];self.count.setText('0 张');self.bar.setValue(0)
        self.status.setText('可先扫描目录，或直接试转' if self.paths[0].text() else '等待选择文件夹')
    def autofill(self):
        p=self.paths[0].text().strip().strip('"')
        if p and p!=self.source:
            self.source=p
            self.paths[1].setText(p+('_JPG' if self.direction else '_HEIC'))
            self.paths[2].setText(p+'_原片备份')
            self.clear()
    def pick(self,i):
        p=QFileDialog.getExistingDirectory(self,'选择文件夹',self.paths[i].text())
        if p:
            self.paths[i].setText(os.path.normpath(p))
            if i==0:self.autofill()
    def dragEnterEvent(self,e):
        if self.left.isEnabled() and e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        p=e.mimeData().urls()[0].toLocalFile()
        if p and Path(p).is_dir() and self.left.isEnabled():
            self.paths[0].setText(os.path.normpath(p));self.autofill();self.start('scan')
    def lock(self,busy):
        for b in [self.left,self.empty,*self.tabs.buttons()]:b.setEnabled(not busy)
        self.pause.setEnabled(busy);self.stop.setEnabled(busy);self.pause.setText('暂停')
    def start(self,action):
        self.autofill()
        try:
            paths=[x.text().strip().strip('"') for x in self.paths]
            src,out,bak=[Path(x).resolve() for x in paths]
            if not paths[0] or not src.is_dir():raise ValueError('请选择照片目录')
            if action!='scan':
                if not all(paths) or any(a==b or a in b.parents or b in a.parents for a,b in ((src,out),(src,bak),(out,bak))):raise ValueError('三个目录须独立，不能互相包含')
                if action=='go':
                    if src.drive!=bak.drive:raise ValueError('原片和备份需在同一磁盘')
            if action=='test':out=out/('试转_'+stamp())
            q=MODES[self.direction][self.mode.currentText()]
            cut=int(self.cut.currentText()[:-1]) if self.cut.currentIndex() else -math.inf
        except Exception as e:return self.warn(e)
        self.clear();self.lock(True);self.stack.setCurrentIndex(1)
        self.folder=out if action!='scan' else None
        self.status.setText('正在查找照片…')
        self.job=Job((src,out,bak,self.direction,q,cut,action))
        self.job.request.connect(self.confirm)
        self.job.record.connect(self.add)
        self.job.progress.connect(self.update_progress)
        self.job.summary.connect(self.status.setText)
        self.job.finished.connect(self.unlock)
        self.job.start()
    def confirm(self,detail):
        job=self.job
        if job.stop:return
        info,counts,n=detail
        src,out,bak,direction,q,cut,action=job.args
        self.count.setText(f'可转换 {sum(counts[:2])} 张')
        self.status.setText(info)
        text=f'{info}\n实况 {counts[2]} 张   ·   同名 {counts[3]} 张   ·   其他 {counts[4]} 张\n\n{self.go.text()}    {self.mode.currentText()}\n来源   {src}\n输出   {out}\n'
        if action=='test':text+=f'\n本次试转 {n} 张，原片保持原位。'
        else:
            text+=f'备份   {bak}\n\n通过校验后移动原片。'
            if not direction and cut!=-math.inf:text+=f'低于 {cut}% 节省门槛的照片保留原位。'
        job.accepted=QMessageBox.question(self,'确认试转' if action=='test' else '确认转换',text+'\n继续吗？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
        job.decision.set()
    def unlock(self):self.lock(False)
    def update_progress(self,n,text):
        self.bar.setValue(n);self.status.setText(text)
    def add(self,rec):
        name,r,pair=rec
        t=self.table;i=t.rowCount();t.insertRow(i);self.pairs.append(pair)
        values=[Path(name).name,r[0],*[f'{v/1e6:.2f}' if v else '—' for v in r[1:3]],r[3] or '—',r[5] or '—',r[-1]]
        for j,v in enumerate(values):
            item=QTableWidgetItem(str(v));item.setToolTip(f'{name}\n{r[-1]}   PSNR {r[4]}')
            if j:item.setTextAlignment(Qt.AlignCenter)
            if j==6:item.setForeground(QColor('#05876e' if pair else '#886126'))
            t.setItem(i,j,item)
        self.count.setText(f'{i+1} 张');t.scrollToBottom()
    def toggle(self):
        if self.job.runflag.is_set():self.job.runflag.clear();self.pause.setText('继续')
        else:self.job.runflag.set();self.pause.setText('暂停')
    def cancel(self):
        self.job.stop=True;self.job.decision.set();self.job.runflag.set();self.status.setText('处理完当前文件后停止…')
    def closeEvent(self,e):
        if self.job and self.job.isRunning():self.cancel();e.ignore()
    def warn(self,msg):QMessageBox.information(self,'ImageShift',str(msg))
    def open_folder(self):
        if self.folder and self.folder.is_dir():os.startfile(self.folder)
        else:self.warn('请先试转或正式转换。')
    def extract(self):
        f=QFileDialog.getOpenFileName(self,'选择 ImageShift 转换的 HEIC','','HEIC (*.heic)')[0]
        if f:
            try:self.warn(unpack(Path(f)))
            except Exception as e:self.warn(e)
    def compare(self,*_):
        i=self.table.currentRow()
        if i<0 or not self.pairs[i]:return self.warn('请选择一张转换成功的照片。')
        try:
            d=QDialog(self);d.setWindowTitle('左侧原片   /   右侧结果     ·     SDR 静态预览')
            d.resize(int(self.width()*.93),int(self.height()*.85))
            layout=QVBoxLayout(d);pair=QHBoxLayout();layout.addLayout(pair)
            views=[]
            for p in self.pairs[i]:
                view=QGraphicsView();scene=QGraphicsScene(view);view.setScene(scene)
                scene.addPixmap(pix(load_image(p)));view.setDragMode(QGraphicsView.ScrollHandDrag)
                view.setRenderHint(QPainter.SmoothPixmapTransform);views.append(view);pair.addWidget(view)
            for a,b in (views,views[::-1]):
                a.horizontalScrollBar().valueChanged.connect(b.horizontalScrollBar().setValue)
                a.verticalScrollBar().valueChanged.connect(b.verticalScrollBar().setValue)
            def fit():
                for view in views:view.fitInView(view.sceneRect(),Qt.KeepAspectRatio)
            def full():
                for view in views:view.resetTransform();view.scale(1/view.devicePixelRatioF(),1/view.devicePixelRatioF())
            layout.addLayout(row(None,button('适应窗口',fit),button('原始像素',full),None))
            QTimer.singleShot(0,fit);d.exec();d.deleteLater()
        except Exception as e:self.warn(e)

if __name__=='__main__':
    if sys.platform=='win32':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('ImageShift.PhotoConverter.31')
    app=QApplication(sys.argv);app.setStyle('Fusion')
    app.setWindowIcon(QIcon(str(ASSET/'logo.png')));app.setStyleSheet(STYLE)
    w=Window()
    if sys.argv[1:]==['--self-test']:
        e=Image.Exif()
        e[272]='OPPO Find X8 Ultra'
        e[34665]={37510:b'ASCII\0\0\0oplus_3145762'}
        tag=e.tobytes().replace(b'\x92\x86\x00\x01',b'\x92\x86\x00\x07',1)
        patched=heic_hdr_exif(tag)
        e=Image.Exif()
        e.load(patched)
        assert e.get_ifd(34665)[37510]==b'ASCII\0\0\0oplus_540016674'
        assert heic_hdr_exif(patched)==patched
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);src=root/'src';src.mkdir()
            im=Image.new('RGB',(320,240),'teal');im.save(src/'a.jpg')
            assert process(src/'a.jpg',root/'a.heic',root/'backup/a.jpg',-1,-math.inf)[-1]=='已备份'
            w.tabs.button(1).click()
            assert w.direction==1 and reverse(root/'a.heic',root/'b.jpg',None,95,-math.inf,True)[-1]=='试转通过'
        sys.exit(0)
    w.show();sys.exit(app.exec())
