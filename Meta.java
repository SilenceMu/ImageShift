package cn.shiguang.local;
import java.io.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.*;

final class Meta {
    static final String G="local.uhdr.gainmap.data", I="local.uhdr.gainmap.info";
    static byte[] b(String s){return s.getBytes(StandardCharsets.ISO_8859_1);}
    static String str(byte[] d){return new String(d,StandardCharsets.ISO_8859_1);}
    static byte[] part(byte[] d,int a,int z){
        if(a<0||a>z||z>d.length)throw new IllegalArgumentException("文件结构异常");
        return Arrays.copyOfRange(d,a,z);
    }
    static int find(byte[] d,String s,int pos){
        byte[] key=b(s);
        outer:for(int i=pos;i<=d.length-key.length;i++){
            for(int j=0;j<key.length;j++)if(d[i+j]!=key[j])continue outer;
            return i;
        }return -1;
    }
    static byte[] join(byte[]... items){
        int n=0;for(byte[] d:items)n+=d.length;
        byte[] x=new byte[n];n=0;
        for(byte[] d:items){System.arraycopy(d,0,x,n,d.length);n+=d.length;}return x;
    }
    static byte[] be(int i){return ByteBuffer.allocate(4).putInt(i).array();}
    static int u(byte[] d,int p,int n){
        if(n<0||n>8)throw new IllegalArgumentException();
        long a=0;for(int i=0;i<n;i++)a=(a<<8)|(d[p+i]&255);
        if(a<0||a>Integer.MAX_VALUE)throw new IllegalArgumentException("数据过大");return(int)a;
    }
    static int jpegEnd(byte[] d){
        int p=2;
        while((d[p]&255)==255&&((d[p+1]&240)==224||d[p+1]==(byte)254)){
            int n=u(d,p+2,2);if(n<2)throw new IllegalArgumentException();p+=2+n;
        }return p;
    }
    static byte[] segment(int k,byte[] v){
        if(v.length>65533)throw new IllegalArgumentException("元数据超长");
        int n=v.length+2;return join(new byte[]{-1,(byte)k,(byte)(n>>8),(byte)n},v);
    }
    static byte[] jpegExif(byte[] d){
        int end=jpegEnd(d),p=2;
        while(p<end){
            int z=p+2+u(d,p+2,2);
            if(d[p+1]==-31&&z-p>=10&&str(part(d,p+4,p+10)).equals("Exif\0\0"))return part(d,p+4,z);
            p=z;
        }return new byte[0];
    }
    static byte[] heicExif(byte[] d){
        int id=-1,p=find(d,"infe",0);
        while(p>=0&&p<Math.min(4000000,d.length-18)){
            int n=d[p+4]==2?2:4;
            if(str(part(d,p+10+n,p+14+n)).equals("Exif")){id=u(d,p+8,n);break;}
            p=find(d,"infe",p+4);
        }
        if(id<0)return new byte[0];
        p=find(d,"iloc",0);if(p<4)throw new IllegalArgumentException("HEIC 索引缺失");
        int v=d[p+4],off=(d[p+8]&255)>>4,len=d[p+8]&15,base=(d[p+9]&255)>>4,ix=v>0?d[p+9]&15:0;
        p+=10;int w=v<2?2:4,count=u(d,p,w);p+=w;
        for(int i=0;i<count;i++){
            int item=u(d,p,w);p+=w;
            int method=0;if(v>0){method=u(d,p,2)&15;p+=2;}
            p+=2;int start=u(d,p,base);p+=base;
            int num=u(d,p,2);p+=2;
            if(item==id){
                if(method!=0||num!=1)throw new IllegalArgumentException("EXIF 分段不支持");
                int a=start+u(d,p+ix,off),z=a+u(d,p+ix+off,len);
                int t=a+4+u(d,a,4);
                if(z-t>65527)throw new IllegalArgumentException("EXIF 超长");
                return join(b("Exif\0\0"),part(d,t,z));
            }
            p+=num*(ix+off+len);
        }throw new IllegalArgumentException("EXIF 索引失效");
    }
    static byte[] mark(byte[] x){
        if(x.length<16||find(x,"OPPO Find X8 Ultra",0)<0)return x;
        ByteOrder o=x[6]=='I'?ByteOrder.LITTLE_ENDIAN:ByteOrder.BIG_ENDIAN;
        ByteBuffer t=ByteBuffer.wrap(x).order(o);
        int p=6+t.getInt(10);
        for(int a=0;a<2;a++){
            int count=t.getShort(p)&65535,next=-1;
            for(int i=0;i<count;i++){
                int j=p+2+i*12,k=t.getShort(j)&65535;
                if(a==0&&k==34665){next=6+t.getInt(j+8);break;}
                if(a==1&&k==37510){
                    int type=t.getShort(j+2),n=t.getInt(j+4),s=6+t.getInt(j+8);
                    if((type!=7&&type!=2)||n<7||n>64)return x;
                    String raw=str(part(x,s,s+n));
                    Matcher m=Pattern.compile("(?i)oplus_([0-9]+)").matcher(raw);
                    if(!m.find()||m.start()!=(type==7?8:0))return x;
                    long val=Long.parseLong(m.group(1));
                    if((val&0x20000000L)!=0)return x;
                    byte[] v=b(raw.substring(0,m.start(1))+(val|0x20000000L)+raw.substring(m.end(1)));
                    int at=x.length+(x.length&1);
                    byte[] result=join(Arrays.copyOf(x,at),v);
                    ByteBuffer.wrap(result).order(o).putInt(j+4,v.length).putInt(j+8,at-6);return result;
                }
            }
            if(next<0)break;p=next;
        }return x;
    }
    static LinkedHashMap<String,byte[]> fields(byte[] d){
        int z=d.length;String sig=str(part(d,z-8,z-4));
        if(!sig.equals("jxrs")&&!sig.equals("wtmk"))throw new IllegalArgumentException("未识别的 HDR 尾部");
        int j=z-ByteBuffer.wrap(d).order(ByteOrder.LITTLE_ENDIAN).getInt(z-4);
        if(j<0||z-j>200000)throw new IllegalArgumentException();
        String json=str(part(d,j,z-9));
        Matcher m=Pattern.compile("\\{\"length\":(\\d+),\"name\":\"([a-zA-Z0-9._-]+)\",\"offset\":(\\d+),\"version\":1\\}").matcher(json);
        TreeMap<Integer,String> order=new TreeMap<>();Map<String,byte[]> vals=new HashMap<>();
        while(m.find()){
            int len=Integer.parseInt(m.group(1)),pos=j-Integer.parseInt(m.group(3));
            if(pos+len>j)throw new IllegalArgumentException();
            order.put(pos,m.group(2));vals.put(m.group(2),part(d,pos,pos+len));
        }
        if(order.isEmpty()||order.size()!=json.split("\\{").length-1||!vals.containsKey("private.emptyspace"))throw new IllegalArgumentException("未知私有索引");
        LinkedHashMap<String,byte[]> r=new LinkedHashMap<>();
        for(String name:order.values())r.put(name,vals.get(name));return r;
    }
    static byte[] tail(LinkedHashMap<String,byte[]> f){
        f.put("private.emptyspace",new byte[4]);
        ByteArrayOutputStream buf=new ByteArrayOutputStream();
        int size=0;for(byte[] x:f.values())size+=x.length;
        TreeMap<String,String> lines=new TreeMap<>();
        for(Map.Entry<String,byte[]> e:f.entrySet()){
            byte[] x=e.getValue();String k=e.getKey();
            lines.put(k,"{\"length\":"+x.length+",\"name\":\""+k+"\",\"offset\":"+(size-buf.size())+",\"version\":1}");
            buf.write(x,0,x.length);
        }
        byte[] js=b("["+String.join(",",lines.values())+"]\0jxrs");
        byte[] result=join(buf.toByteArray(),js,ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(js.length+4).array());
        ByteBuffer.wrap(result).putInt(result.length);return result;
    }
    static float attr(String x,String key,boolean power){
        Matcher m=Pattern.compile("hdrgm:"+key+"=\"([0-9.eE+-]+)\"").matcher(x);
        if(!m.find())throw new IllegalArgumentException("增益参数缺失");
        double n=Double.parseDouble(m.group(1));if(power)n=Math.pow(2,n);
        if(Math.abs(n-4.92610836)<0.00001)n=4.92610836;
        if(!Double.isFinite(n))throw new IllegalArgumentException();return(float)n;
    }
    static byte[] forwardTail(byte[] jpg){
        int end=jpegEnd(jpg),mp=find(jpg,"MPF\0",0);
        if(mp<0||mp>1048576)throw new IllegalArgumentException("缺少 MPF");
        int t=mp+4;ByteBuffer bb=ByteBuffer.wrap(jpg).order(jpg[t]=='M'?ByteOrder.BIG_ENDIAN:ByteOrder.LITTLE_ENDIAN);
        int pos=t+bb.getInt(t+4),entry=-1;
        for(int j=0;j<(bb.getShort(pos)&65535);j++){
            int a=pos+2+j*12;
            if((bb.getShort(a)&65535)==0xb002&&bb.getInt(a+4)==32)entry=t+bb.getInt(a+8)+16;
        }
        if(entry<0)throw new IllegalArgumentException("不支持的多图结构");
        int off=t+bb.getInt(entry+8),len=bb.getInt(entry+4);
        if(u(jpg,off,2)!=65496||u(jpg,off+len-2,2)!=65497)throw new IllegalArgumentException("增益图异常");
        byte[] gain=part(jpg,off,off+len);
        String x=str(part(gain,0,Math.min(8192,gain.length)));
        ByteBuffer info=ByteBuffer.allocate(80).order(ByteOrder.LITTLE_ENDIAN);
        info.putFloat(1);
        for(String key:new String[]{"GainMapMin","GainMapMax","Gamma","OffsetSDR","OffsetHDR"}){
            float n=attr(x,key,key.startsWith("Gain"));for(int i=0;i<3;i++)info.putFloat(n);
        }
        info.putFloat(attr(x,"HDRCapacityMin",true)).putFloat(attr(x,"HDRCapacityMax",true)).putFloat(attr(x,"GainMapMax",true)).putFloat(0);
        LinkedHashMap<String,byte[]> f=fields(jpg);
        byte[] tr=f.get("hdr.transform.data");
        if(tr!=null&&tr.length==4220&&ByteBuffer.wrap(tr).order(ByteOrder.LITTLE_ENDIAN).getFloat()==1.3f){
            tr=Arrays.copyOf(tr,4300);ByteBuffer.wrap(tr).order(ByteOrder.LITTLE_ENDIAN).putFloat(1.4f);f.put("hdr.transform.data",tr);
        }
        f.put(G,gain);f.put(I,info.array());
        byte[] header=part(jpg,2,Math.max(end,mp+86)),name=b("SGAPP3-original");
        byte[] archive=join(be(header.length+9+name.length),b("uuid"),name,new byte[1],header);
        return join(archive,tail(f));
    }
    static String xml(String attr,String body){
        return "<x:xmpmeta xmlns:x=\"adobe:ns:meta/\"><rdf:RDF xmlns:rdf=\"http://www.w3.org/1999/02/22-rdf-syntax-ns#\"><rdf:Description rdf:about=\"\" xmlns:hdrgm=\"http://ns.adobe.com/hdr-gain-map/1.0/\" hdrgm:Version=\"1.0\" "+attr+">"+body+"</rdf:Description></rdf:RDF></x:xmpmeta>";
    }
    static byte[] xmp(String x){return segment(225,b("http://ns.adobe.com/xap/1.0/\0"+x));}
    static byte[] reverse(byte[] encoded,byte[] ex,byte[] src,boolean hdr){
        byte[] app=ex.length>0?segment(225,ex):new byte[0];
        int p=jpegEnd(encoded);
        if(!hdr)return join(part(encoded,0,p),app,part(encoded,p,encoded.length));
        LinkedHashMap<String,byte[]> f=fields(src);byte[] g=f.remove(G),v=f.remove(I);
        if(g==null||v==null||v.length!=80)throw new IllegalArgumentException("缺少增益图");
        if(find(g,"hdrgm:Version",0)<0){
            ByteBuffer data=ByteBuffer.wrap(v).order(ByteOrder.LITTLE_ENDIAN);
            StringBuilder attrs=new StringBuilder();
            String[] keys={"GainMapMin","GainMapMax","Gamma","OffsetSDR","OffsetHDR","HDRCapacityMin","HDRCapacityMax"};
            int[] offsets={1,4,7,10,13,16,17};
            for(int i=0;i<keys.length;i++){
                int off=offsets[i]*4;double n=data.getFloat(off);
                if(i<5&&(n!=data.getFloat(off+4)||n!=data.getFloat(off+8)))throw new IllegalArgumentException("不支持分通道增益");
                if(i<2||i>4)n=Math.log(n)/Math.log(2);
                if(!Double.isFinite(n))throw new IllegalArgumentException();
                attrs.append(" hdrgm:"+keys[i]+"=\""+n+"\"");
            }
            g=join(part(g,0,2),xmp(xml(attrs+" hdrgm:BaseRenditionIsHDR=\"False\"","")),part(g,2,g.length));
        }
        String body="<Container:Directory><rdf:Seq><rdf:li rdf:parseType=\"Resource\"><Container:Item Item:Semantic=\"Primary\" Item:Mime=\"image/jpeg\"/></rdf:li><rdf:li rdf:parseType=\"Resource\"><Container:Item Item:Semantic=\"GainMap\" Item:Mime=\"image/jpeg\" Item:Length=\""+g.length+"\"/></rdf:li></rdf:Seq></Container:Directory>";
        byte[] meta=xmp(xml("xmlns:Container=\"http://ns.google.com/photos/1.0/container/\" xmlns:Item=\"http://ns.google.com/photos/1.0/container/item/\"",body));
        byte[] prefix=join(part(encoded,0,p),app,meta);
        int size=prefix.length+90+encoded.length-p;
        ByteBuffer m=ByteBuffer.allocate(86);
        m.put(b("MPF\0MM")).putShort((short)42).putInt(8).putShort((short)3);
        m.putInt(0xb0000007).putInt(4).put(b("0100")).putInt(0xb0010004).putInt(1).putInt(2).putInt(0xb0020007).putInt(32).putInt(50).putInt(0);
        m.putInt(0x30000).putInt(size).putLong(0).putInt(0).putInt(g.length).putInt(size-prefix.length-8).putInt(0);
        return join(prefix,segment(226,m.array()),part(encoded,p,encoded.length),g,tail(f));
    }
}

