from oppo import heic_hdr_exif,attachments,read_parts,unpack
from pathlib import Path
import os, io, tempfile, math
import numpy as np
import pillow_heif as heif
from PIL import Image, ImageOps

LIVE, HDR, STD, OTHER = '实况', 'HDR', '普通', '特殊'
def classify(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.format not in ('JPEG','MPO'):
            raise ValueError('非 JPEG 文件')
        x=im.info.get('xmp',b'').lower()
        if any(k in x for k in (b'motionphoto', b'microvideo',b'video/mp4')) or any(k in data for k in (b'ftypisom',b'ftypmp4',b'ftypqt ',b'ftyp3gp',b'ftypiso',b'MotionPhoto_Data')):
            return LIVE
        if b'gainmap' in x or b'hdrgm' in x or b'urn:iso:std:iso:ts:21496' in data:
            return HDR
        if not im.info.get('mp') and data[-8:-4] in (b'jxrs',b'wtmk'):
            return STD
        if im.info.get('mp') or not data.endswith(b'\xff\xd9'):
            return OTHER
        return STD

def metrics(a,b):
    if a.size!=b.size or b.mode!='RGB':
        raise ValueError('尺寸或色彩模式异常')
    error=0
    total=count=0
    for y in range(0,a.height,192):
        box=(0,y,a.width,min(y+192,a.height))
        u,v=[np.asarray(i.crop(box),dtype=np.float32) for i in (a,b)]
        error+=np.sum((u-v)**2,dtype=np.float64)
        h,w=u.shape[:2]
        if min(h,w)>=8:
            def blocks(z):
                return (z[:h//8*8,:w//8*8] @ np.array([.299,.587,.114],np.float32)).reshape(h//8,8,w//8,8)
            x,z=blocks(u),blocks(v)
            def avg(t):return t.mean(axis=(1,3))
            m,n=avg(x),avg(z)
            s=((2*m*n+6.5025)*(2*(avg(x*z)-m*n)+58.5225))/((m*m+n*n+6.5025)*(avg(x*x)+avg(z*z)-m*m-n*n+58.5225))
            total+=s.sum(dtype=np.float64)
            count+=s.size
    return ('∞' if not error else f'{10*math.log10(255**2*a.width*a.height*3/error):.2f}',f'{total/count:.5f}' if count else '-')

def process(src,out,bak,q,minimum,trial=False):
    stat=src.stat()
    data=src.read_bytes()
    kind=classify(data)
    row=[kind,len(data),'','','','','']
    def finish(msg):
        row[-1]=msg
        return row
    if kind in (LIVE,OTHER):
        return finish('跳过 · 保护原片')
    if out.exists() or (not trial and bak.exists()):
        return finish('跳过 · 同名文件已存在')
    with Image.open(io.BytesIO(data)) as im:
        if im.mode!='RGB':
            return finish('跳过 · 非 RGB')
        ori=im.getexif().get(274,1)
        if ori not in range(1,9):return finish('跳过 · 方向异常')
        meta={k:im.info[k] for k in ('exif','icc_profile','xmp') if im.info.get(k) and not (kind==HDR and k=='xmp')}
        if kind==HDR and 'exif' in meta:
            meta['exif']=heic_hdr_exif(meta['exif'])
        raw=im.tobytes()
        image=heif.from_bytes('RGB',im.size,raw)
        del raw
        opts=dict(chroma='444',matrix_coefficients=0,full_range_flag=1,save_nclx_profile=True) if q==-1 else dict(chroma='420')
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=out.parent,delete=False,suffix='.part') as f:
            tmp=Path(f.name)
        try:
            image.save(str(tmp),quality=q,tile_size=512 if kind==HDR and q!=-1 else 0,**meta,**opts)
            del image
            extra=attachments(im,data,kind==HDR)
            # Keep the private OPPO blocks immediately after mdat.
            with tmp.open('r+b') as handle:
                end=handle.seek(0,2)
                pos=0
                while pos<end:
                    handle.seek(pos)
                    length=int.from_bytes(handle.read(4))
                    typ=handle.read(4)
                    if length<8:break
                    if typ==b'mdat' and pos+length==end:
                        handle.seek(pos)
                        handle.write((length+int.from_bytes(extra[:4])).to_bytes(4))
                        break
                    pos+=length
                handle.seek(end)
                handle.write(extra)
            check=tmp.read_bytes()
            offset,parts=read_parts(check)
            if check[offset:]!=extra:raise ValueError('扩展数据不一致')
            del check,extra,parts
            decoded=heif.open_heif(str(tmp))
            for key,value in meta.items():
                if decoded.info.get(key)!=value:
                    raise ValueError(key+' 内容不一致')
            result=decoded.to_pillow()
            base=ImageOps.exif_transpose(im) if ori!=1 else im
            row[2]=tmp.stat().st_size
            saving=100*(1-row[2]/len(data))
            row[3]=f'{saving:.2f}'
            row[4:6]=metrics(base,result)
            if q==-1 and row[4]!='∞':raise ValueError('像素不一致')
            if not trial and saving<minimum:return finish('跳过 · 节省不足')
            os.utime(tmp,ns=(stat.st_atime_ns,stat.st_mtime_ns))
            if not trial:
                if out.exists() or bak.exists():return finish('跳过 · 同名冲突')
                bak.parent.mkdir(parents=True,exist_ok=True)
                if bak.parent.stat().st_dev!=stat.st_dev:raise ValueError('备份必须与原片同盘')
                if src.read_bytes()!=data:raise ValueError('源文件已变更')
            tmp.rename(out)
            if trial:return finish('试转通过')
            try:
                src.rename(bak) # Windows refuses existing targets
            except OSError as e:
                return finish('已输出，原片移动失败 '+str(e))
            return finish('已备份')
        finally:
            tmp.unlink(missing_ok=True)

