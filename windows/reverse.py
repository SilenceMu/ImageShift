from engine import *
from oppo import fields,GAIN,INFO,struct,json,gain_info

def heic_type(data):
    if b'mpvd' in data or b'MotionPhoto' in data or b'live.subVideo' in data:return LIVE
    if data[-8:-4] in (b'jxrs',b'wtmk') and GAIN in fields(data)[0]:return HDR
    return STD

def packet(attrs,content=''):
    return (f'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:hdrgm="http://ns.adobe.com/hdr-gain-map/1.0/" hdrgm:Version="1.0" {attrs}>{content}</rdf:Description></rdf:RDF></x:xmpmeta>').encode()

def jpeg_gain(d):
    parts,index=fields(d)
    gain=parts[GAIN]
    params=struct.unpack('<20f',parts[INFO])
    if b'hdrgm:Version' not in gain:
        if not all(params[i]==params[i+1]==params[i+2] for i in (1,4,7,10,13)):raise ValueError('仅支持等通道增益参数')
        values=[math.log2(params[1]),math.log2(params[4]),params[7],params[10],params[13],math.log2(params[16]),math.log2(params[17])]
        keys='GainMapMin GainMapMax Gamma OffsetSDR OffsetHDR HDRCapacityMin HDRCapacityMax'.split()
        x=packet(' '.join(f'hdrgm:{k}="{v:.9g}"' for k,v in zip(keys,values))+' hdrgm:BaseRenditionIsHDR="False"')
        v=b'http://ns.adobe.com/xap/1.0/\0'+x
        gain=gain[:2]+b'\xff\xe1'+(len(v)+2).to_bytes(2)+v+gain[2:]
    with Image.open(io.BytesIO(gain)) as check:
        check.load()
        if gain_info(check)!=parts[INFO]:raise ValueError('增益参数不匹配')
    xmp=packet('xmlns:Container="http://ns.google.com/photos/1.0/container/" xmlns:Item="http://ns.google.com/photos/1.0/container/item/"',
      '<Container:Directory><rdf:Seq><rdf:li rdf:parseType="Resource"><Container:Item Item:Semantic="Primary" Item:Mime="image/jpeg"/></rdf:li>'
      f'<rdf:li rdf:parseType="Resource"><Container:Item Item:Semantic="GainMap" Item:Mime="image/jpeg" Item:Length="{len(gain)}"/></rdf:li></rdf:Seq></Container:Directory>')
    try:tail=read_parts(d)[1]['OPPO-original.bin']
    except (ValueError,KeyError):
        raw=bytearray(4)
        items=[dict(length=4,name='private.emptyspace',version=1,offset=0)]
        for entry in sorted(index,key=lambda r:-r['offset']):
            k=entry['name']
            if k in (GAIN,INFO,'private.emptyspace'):continue
            items.append(dict(entry,offset=len(raw)))
            raw.extend(parts[k])
        for item in items:item['offset']=len(raw)-item['offset']
        js=json.dumps(sorted(items,key=lambda r:r['name']),separators=(',',':')).encode()+b'\0jxrs'
        raw.extend(js+(len(js)+4).to_bytes(4,'little'))
        raw[:4]=len(raw).to_bytes(4)
        tail=bytes(raw)
    return xmp,gain,tail

def join_mpf(primary,gain,tail):
    pos=2
    while primary[pos]==255 and 224<=primary[pos+1]<=239:
        pos+=2+int.from_bytes(primary[pos+2:pos+4])
    head=bytes.fromhex('4d4d002a000000080003b00000070000000430313030b00100040000000100000002b0020007000000200000003200000000')
    size=len(primary)+90
    segment=b'\xff\xe2\0XMPF\0'+head+struct.pack('>8I',0x30000,size,0,0,0,len(gain),size-pos-8,0)
    return primary[:pos]+segment+primary[pos:]+gain+tail

def reverse(src,out,bak,q,minimum,trial=False):
    stat=src.stat()
    d=src.read_bytes()
    kind=heic_type(d)
    row=[kind,len(d),'','','','','']
    def done(msg):
        row[-1]=msg
        return row
    if kind==LIVE:return done('实况保留')
    if out.exists() or (not trial and bak.exists()):return done('同名保留')
    h=heif.open_heif(d)
    if len(h)>1:return done('多帧保留')
    im=h.to_pillow()
    if im.mode!='RGB':return done('非 RGB 保留')
    meta={k:im.info[k] for k in ('exif','icc_profile','xmp') if im.info.get(k)}
    if kind==HDR:meta['xmp'],gain,tail=jpeg_gain(d)
    buf=io.BytesIO()
    im.save(buf,'JPEG',quality=q,subsampling=0 if q>=95 else 2,**meta)
    data=buf.getvalue()
    if kind==HDR:data=join_mpf(data,gain,tail)
    out.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=out.parent,delete=False,suffix='.part') as f:tmp=Path(f.name)
    try:
        tmp.write_bytes(data)
        with Image.open(tmp) as check:
            check.load()
            for k,v in meta.items():
                if check.info.get(k)!=v:raise ValueError(k+' 校验失败')
            if kind==HDR:
                item=check._getmp()[45058][1]
                start=check.info['mpoffset']+item['DataOffset']
                if item['Size']!=len(gain) or tmp.read_bytes()[start:]!=gain+tail:raise ValueError('MPF 索引不匹配')
            row[4:6]=metrics(im,check)
        row[2]=len(data)
        saving=100*(1-len(data)/len(d))
        row[3]=f'{saving:.2f}'
        if not trial and saving<minimum:return done('节省不足')
        os.utime(tmp,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        if not trial:
            bak.parent.mkdir(parents=True,exist_ok=True)
            if stat.st_dev!=bak.parent.stat().st_dev or src.read_bytes()!=d:raise ValueError('跨盘或源文件已变更')
        tmp.rename(out)
        if trial:return done('试转通过')
        try:src.rename(bak)
        except OSError:return done('已输出，移动失败')
        return done('已备份')
    finally:tmp.unlink(missing_ok=True)
