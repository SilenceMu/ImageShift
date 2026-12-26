"""Find X8 Ultra JPEG MPF gain map and OPlus private trailer."""
import io, json, struct, re, warnings, math
from PIL import Image
MAGIC=bytes.fromhex('b2ac3682ab064133bb6249fe25ea233d')
GAIN='local.uhdr.gainmap.data'
INFO='local.uhdr.gainmap.info'

def fields(tail):
    if tail[-8:-4] not in (b'jxrs',b'wtmk'):raise ValueError('未识别的 OPPO 尾部')
    j=len(tail)-int.from_bytes(tail[-4:],'little')
    if j<0 or tail[-9]!=0:raise ValueError('索引长度异常')
    items=json.loads(tail[j:-9])
    parts={}
    for item in items:
        start=j-item['offset']
        end=start+item['length']
        name=item['name']
        if not 0<=start<=end<=j or name in parts:raise ValueError('私有索引越界')
        parts[name]=tail[start:end]
    return parts,items

def gain_info(img):
    x=img.info['xmp']
    if b'BaseRenditionIsHDR="True"' in x:raise ValueError('不支持反向增益图')
    def get(name):
        v=float(re.search(b'hdrgm:'+name.encode()+b'="([^"]+)"',x)[1])
        if not math.isfinite(v):raise ValueError('参数异常')
        return v
    lo,hi=2**get('GainMapMin'),2**get('GainMapMax')
    if abs(hi-4.92610836)<.00001:hi=4.92610836
    amin,amax=2**get('HDRCapacityMin'),2**get('HDRCapacityMax')
    if abs(amax-hi)<.00001:amax=hi
    values=[1.]+[lo]*3+[hi]*3+[get('Gamma')]*3+[get('OffsetSDR')]*3+[get('OffsetHDR')]*3+[amin,amax,hi,0.]
    return struct.pack('<20f',*values)

def trailer(tail,gain):
    parts,items=fields(tail)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',UserWarning)
        with Image.open(io.BytesIO(gain)) as g:
            g.load()
            info=gain_info(g)
    tr=parts.get('hdr.transform.data',b'')
    if len(tr)==4220 and tr[:4]==struct.pack('<f',1.3):
        parts['hdr.transform.data']=struct.pack('<f',1.4)+tr[4:]+bytes(80)
    parts[GAIN]=gain
    parts[INFO]=info
    parts['private.emptyspace']=bytes(4)
    versions={i['name']:i['version'] for i in items}
    names=['private.emptyspace']+[i['name'] for i in sorted(items,key=lambda i:-i['offset']) if i['name'] not in ('private.emptyspace',GAIN,INFO)]+[GAIN,INFO]
    data=b''.join(parts[n] for n in names)
    records=[]
    offset=len(data)
    for n in names:
        size=len(parts[n])
        records.append(dict(length=size,name=n,offset=offset,version=versions.get(n,1)))
        offset-=size
    index=json.dumps(sorted(records,key=lambda i:i['name']),separators=(',',':')).encode()+b'\0jxrs'
    result=data+index+(len(index)+4).to_bytes(4,'little')
    return len(result).to_bytes(4)+result[4:]

def attachments(im,data,hdr):
    # Archive all APP and COM segments including original MPF, XMP and QTI.
    header=b''.join(bytes([255,254 if k=='COM' else 224+int(k[3:])])+(len(v)+2).to_bytes(2)+v for k,v in im.applist)
    original=extra=b''
    if hdr:
        entries=im._getmp()[45058]
        if len(entries)!=2:raise ValueError('未知多图结构')
        g=entries[1]
        pos=im.info['mpoffset']+g['DataOffset']
        gain=data[pos:pos+g['Size']]
        if data[pos-2:pos]!=b'\xff\xd9' or not gain.endswith(b'\xff\xd9'):raise ValueError('增益图边界异常')
        original=data[pos+len(gain):]
        extra=trailer(original,gain)
        qti=b''.join(v[19:] for k,v in im.applist if k=='APP4' and v.startswith(b'QTI Debug Metadata\0'))
        if qti:
            qti=b'QTI Debug Metadata\0'+qti
            extra=(len(qti)+4).to_bytes(4)+qti+extra
    elif data[-8:-4] in (b'jxrs',b'wtmk'):
        _,index=fields(data)
        start=len(data)-int.from_bytes(data[-4:],'little')-max(item['offset'] for item in index)
        if data[start-2:start]!=b'\xff\xd9':raise ValueError('私有数据边界异常')
        extra=data[start:]
    body=MAGIC+struct.pack('>II',len(header),len(original))+header+original
    return (len(body)+8).to_bytes(4)+b'uuid'+body+extra

def read_parts(data):
    start=data.find(b'uuid'+MAGIC)-4
    if start<0:raise ValueError('没有 ImageShift 附加数据')
    while start+8<=len(data):
        n=int.from_bytes(data[start:start+4])
        if n<8 or start+n>len(data):break
        if data[start+4:start+24]==b'uuid'+MAGIC:
            h,t=struct.unpack_from('>II',data,start+24)
            if n!=32+h+t:raise ValueError('存档长度异常')
            a=start+32
            items={'APP-COM.bin':data[a:a+h]}
            if t:
                items['OPPO-original.bin']=data[a+h:a+h+t]
                values,_=fields(data[start+n:])
                items['GainMap.jpg']=values[GAIN]
                items['GainMap-info.bin']=values[INFO]
                for k,v in fields(items['OPPO-original.bin'])[0].items():
                    if k=='hdr.transform.data' and len(v)==4220 and values.get(k)==struct.pack('<f',1.4)+v[4:]+bytes(80):continue
                    if k!='private.emptyspace' and values.get(k)!=v:raise ValueError('私有数据校验失败 '+k)
            elif len(data)>start+n:
                items['OPPO-original.bin']=data[start+n:]
            return start,items
        start+=n
    raise ValueError('没有 ImageShift 附加数据')

def unpack(path):
    _,items=read_parts(path.read_bytes())
    directory=path.with_name(path.stem+'_附加数据')
    directory.mkdir()
    for name,value in items.items():(directory/name).write_bytes(value)
    return directory

HEIC_HDR_FLAG = 1 << 29

def heic_hdr_exif(original):
    """Apply the Find X8 Ultra A-test flag without relocating existing TIFF data."""
    exif=Image.Exif()
    exif.load(original)
    if exif.get(272)!='OPPO Find X8 Ultra' or 34665 not in exif:
        return original
    order='>' if original[6:8]==b'MM' else '<'
    pos=6+exif[34665]
    if pos<14 or pos+2>len(original):raise ValueError('EXIF 偏移异常')
    for i in range(struct.unpack_from(order+'H',original,pos)[0]):
        j=pos+2+12*i
        tag,kind,n,p=struct.unpack_from(order+'HHII',original,j)
        if tag!=37510 or kind not in (2,7) or n<=4:continue
        if p+6+n>len(original):raise ValueError('EXIF 注释越界')
        raw=original[p+6:p+6+n]
        prefix=b'ASCII\0\0\0' if kind==7 else b''
        if not raw.startswith(prefix):return original
        match=re.fullmatch(rb'(?i:oplus_)([0-9]{1,20})(\x00*)',raw[len(prefix):])
        if not match:return original
        value=int(match[1])
        if value & HEIC_HDR_FLAG:return original
        # Keep both capitalization and TIFF type, including edited ASCII tags.
        new=raw[:len(prefix)+6]+str(value|HEIC_HDR_FLAG).encode()+match[2]
        out=bytearray(original)
        if len(out)%2:out.append(0)
        struct.pack_into(order+'II',out,j+4,len(new),len(out)-6)
        out.extend(new)
        updated=Image.Exif()
        updated.load(bytes(out))
        actual=updated.get_ifd(34665)[37510]
        expected=new if kind==7 else new.rstrip(b'\0').decode('ascii')
        if actual!=expected:raise ValueError('OPPO HDR 标记校验失败')
        return bytes(out)
    return original
