package cn.shiguang.local;
import android.app.*;
import android.os.*;
import android.content.*;
import android.database.Cursor;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.view.*;
import android.widget.*;
import androidx.heifwriter.HeifWriter;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.text.SimpleDateFormat;


public class Main extends Activity {
    static {System.loadLibrary("scan");}
    static native int flags(byte[] bytes);
    final ExecutorService worker=Executors.newSingleThreadExecutor();
    final int ink=0xff19254a,blue=0xff4056de,muted=0xff556883,white=0xffffffff,light=0xffedf1ff;
    LinearLayout page;
    Button forward,back,choose,go,test,stop;
    TextView folder,info,state,log,limitTitle;
    Spinner quality,limit;
    ProgressBar bar;
    CheckBox backup;
    Uri tree,dir;
    boolean reverse,busy;
    volatile boolean cancel;
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    GradientDrawable rounded(int c){GradientDrawable d=new GradientDrawable();d.setCornerRadius(dp(14));d.setColor(c);return d;}
    TextView txt(String s,int size,int color){
        TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(color);v.setPadding(dp(3),dp(6),dp(3),dp(6));return v;
    }
    Button btn(String s,View.OnClickListener action){
        Button v=new Button(this);v.setText(s);v.setAllCaps(false);v.setTextSize(15);v.setMinHeight(dp(46));v.setMinimumHeight(dp(46));
        v.setBackground(rounded(light));v.setTextColor(blue);v.setOnClickListener(action);return v;
    }
    LinearLayout row(View...views){
        LinearLayout line=new LinearLayout(this);line.setGravity(Gravity.CENTER_VERTICAL);
        for(View v:views){LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,-2,1);lp.setMargins(dp(3),dp(4),dp(3),dp(4));line.addView(v,lp);}
        return line;
    }
    LinearLayout card(){
        LinearLayout c=new LinearLayout(this);c.setOrientation(LinearLayout.VERTICAL);c.setPadding(dp(14),dp(12),dp(14),dp(14));c.setBackground(rounded(white));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.setMargins(0,dp(12),0,0);page.addView(c,lp);return c;
    }
    void options(Spinner s,String...items){
        ArrayAdapter<String> a=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,items);a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);s.setAdapter(a);
    }
    public void onCreate(Bundle b){
        super.onCreate(b);
        ScrollView scroll=new ScrollView(this);scroll.setBackgroundColor(0xfff3f6fc);
        page=new LinearLayout(this);page.setOrientation(LinearLayout.VERTICAL);scroll.addView(page);
        scroll.setOnApplyWindowInsetsListener((v,in)->{
            Insets pad=in.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            page.setPadding(dp(16)+pad.left,dp(14)+pad.top,dp(16)+pad.right,dp(20)+pad.bottom);return in;
        });
        LinearLayout title=new LinearLayout(this);title.setGravity(Gravity.CENTER_VERTICAL);
        ImageView icon=new ImageView(this);icon.setImageResource(R.drawable.logo);title.addView(icon,dp(50),dp(50));
        TextView brand=txt("  ImageShift",21,ink);brand.setTypeface(Typeface.DEFAULT_BOLD);title.addView(brand);
        title.addView(txt("   /   3.1.1",14,muted));page.addView(title);
        LinearLayout box=card();
        forward=btn("JPG  →  HEIC",v->switchTo(false));back=btn("HEIC  →  JPG",v->switchTo(true));box.addView(row(forward,back));
        folder=txt("请选择本地相册文件夹",15,ink);box.addView(folder);
        choose=btn("选择文件夹",v->{
            Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_PREFIX_URI_PERMISSION);
            startActivityForResult(i,5);
        });box.addView(choose);
        box.addView(txt("仅处理本层照片，实况保留原位",13,muted));
        quality=new Spinner(this);limit=new Spinner(this);limitTitle=txt("最低节省",14,muted);
        options(limit,"不限","0%","5%","10%","20%");
        box.addView(row(txt("图像质量",14,muted),quality));box.addView(row(limitTitle,limit));
        backup=new CheckBox(this);backup.setText("仅将成功转换的原片移到备份目录");backup.setTextSize(14);backup.setChecked(true);box.addView(backup);
        info=txt("",13,muted);box.addView(info);
        test=btn("试转 6 张以内",v->scan(true));go=btn("预检并转换",v->scan(false));go.setBackground(rounded(blue));go.setTextColor(white);
        box.addView(row(test,go));
        LinearLayout result=card();state=txt("等待选择文件夹",16,ink);result.addView(state);
        bar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);result.addView(bar,-1,dp(10));
        stop=btn("停止",v->{cancel=true;state.setText("当前文件完成后停止");});result.addView(stop);
        log=txt("",13,muted);log.setTextIsSelectable(true);result.addView(log);
        setContentView(scroll);switchTo(false);lock(false);
    }
    void switchTo(boolean rev){
        reverse=rev;
        for(Button b:new Button[]{forward,back}){boolean on=b==(rev?back:forward);b.setBackground(rounded(on?blue:light));b.setTextColor(on?white:blue);}
        options(quality,"高画质  95","精细  100","均衡  88");
        limitTitle.setVisibility(rev?View.GONE:View.VISIBLE);((View)limit.getParent()).setVisibility(rev?View.GONE:View.VISIBLE);
        limit.setSelection(3);
        info.setText((rev?"变化率为正表示体积增大。":"使用手机 HEIC 编码器。")+"试转不移动原片。请保持应用在前台。");
        log.setText("");bar.setProgress(0);state.setText(dir==null?"等待选择文件夹":"可开始预检");
    }
    void lock(boolean b){
        busy=b;
        for(View v:new View[]{choose,test,go,forward,back,quality,limit,backup}){v.setEnabled(!b);v.setAlpha(b?.55f:1f);}
        stop.setVisibility(b?View.VISIBLE:View.GONE);
        if(b)getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }
    protected void onActivityResult(int r,int c,Intent d){
        super.onActivityResult(r,c,d);if(r!=5||c!=RESULT_OK||d==null||d.getData()==null)return;
        tree=d.getData();String id=DocumentsContract.getTreeDocumentId(tree);dir=DocumentsContract.buildDocumentUriUsingTree(tree,id);
        folder.setText(id);log.setText("");state.setText("可开始预检");
    }
    public void onBackPressed(){if(busy){cancel=true;state.setText("停止后可退出");}else super.onBackPressed();}
    protected void onDestroy(){cancel=true;worker.shutdown();super.onDestroy();}
    static class Item{
        Uri uri;String name;int kind;boolean canMove;
        Item(Uri u,String n,int k,boolean m){uri=u;name=n;kind=k;canMove=m;}
    }
    byte[] read(Uri u)throws Exception{
        try(InputStream in=getContentResolver().openInputStream(u);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] buf=new byte[65536];int n;
            while((n=in.read(buf))!=-1){if(out.size()+n>80*1024*1024)throw new IOException("文件超过 80 MB");out.write(buf,0,n);}
            return out.toByteArray();
        }
    }
    boolean same(Uri u,byte[] data)throws Exception{
        try(InputStream in=getContentResolver().openInputStream(u)){
            int pos=0,n;byte[] buf=new byte[65536];
            while((n=in.read(buf))!=-1){
                if(pos+n>data.length)return false;
                for(int j=0;j<n;j++)if(data[pos+j]!=buf[j])return false;
                pos+=n;
            }return pos==data.length;
        }
    }
    void finishTask(String s){runOnUiThread(()->{state.setText(s);lock(false);});}
    void update(String text,int done,int total){runOnUiThread(()->{bar.setMax(Math.max(1,total));bar.setProgress(done);state.setText(text);});}
    void showLog(String s){runOnUiThread(()->{if(log.length()>10000)log.setText("");log.append(s+"\n");});}
    static String why(Throwable t){String msg=t.getMessage();return msg==null?t.getClass().getSimpleName():msg;}
    int inspect(byte[] d)throws Exception{
        int k=flags(d);
        if(k<0)throw new IOException("类型检测失败");
        if((k&1)!=0)return 1;
        BitmapFactory.Options o=new BitmapFactory.Options();o.inJustDecodeBounds=true;
        BitmapFactory.decodeByteArray(d,0,d.length,o);
        if(o.outWidth<=0||o.outHeight<=0||(long)o.outWidth*o.outHeight>60000000L)throw new IOException("无法解码或超过 6000 万像素");
        if(reverse){
            if(Meta.find(d,"ftyp",0)!=4)throw new IOException("非 HEIC");
            Meta.heicExif(d);
            if(k==2&&!Meta.fields(d).containsKey(Meta.G))throw new IOException("未知 HDR");
        }else{
            if(Meta.u(d,0,2)!=65496)throw new IOException("非 JPEG");
            Meta.jpegExif(d);
            if(k==2)Meta.forwardTail(d);
            else if(Meta.u(d,d.length-2,2)!=65497||Meta.find(d,"MPF\0",0)>=0)throw new IOException("特殊照片");
        }
        return k;
    }
    void scan(boolean trial){
        if(dir==null){choose.performClick();return;}
        cancel=false;lock(true);log.setText("");bar.setProgress(0);
        final boolean move=!trial&&backup.isChecked();
        final int q=new int[]{95,100,88}[quality.getSelectedItemPosition()];
        final int cut=trial||reverse?-1:new int[]{-1,0,5,10,20}[limit.getSelectedItemPosition()];
        worker.execute(()->{
            try{
                List<Item> files=new ArrayList<>(),good=new ArrayList<>();
                Uri children=DocumentsContract.buildChildDocumentsUriUsingTree(tree,DocumentsContract.getDocumentId(dir));
                try(Cursor c=getContentResolver().query(children,new String[]{Document.COLUMN_DOCUMENT_ID,Document.COLUMN_DISPLAY_NAME,Document.COLUMN_FLAGS,Document.COLUMN_MIME_TYPE},null,null,null)){
                    if(c==null)throw new IOException("目录不可读");
                    while(!cancel&&c.moveToNext()){
                        String n=c.getString(1);
                        if(n==null||Document.MIME_TYPE_DIR.equals(c.getString(3))||!n.toLowerCase(Locale.ROOT).matches(reverse?".+\\.hei[cf]":".+\\.jpe?g"))continue;
                        files.add(new Item(DocumentsContract.buildDocumentUriUsingTree(tree,c.getString(0)),n,0,(c.getInt(2)&Document.FLAG_SUPPORTS_MOVE)!=0));
                    }
                }
                int live=0,hdr=0,conflict=0,error=0;
                Set<String> names=new HashSet<>();
                for(Item f:files){
                    if(cancel)break;
                    int at=good.size()+live+conflict+error;
                    update("预检  "+(at+1)+" / "+files.size(),at,files.size());
                    try{
                        f.kind=inspect(read(f.uri));
                        if(f.kind==1){live++;continue;}
                        String key=f.name.substring(0,f.name.lastIndexOf('.')).toLowerCase(Locale.ROOT);
                        if(!names.add(key)){conflict++;continue;}
                        if(f.kind==2)hdr++;
                        good.add(f);
                    }catch(Exception|OutOfMemoryError e){error++;showLog(f.name+"  ·  "+why(e));}
                }
                if(cancel){finishTask("预检已取消");return;}
                String report="共 "+files.size()+" 张，预计可转换 "+good.size()+" 张\n含 HDR "+hdr+" 张，实况 "+live+" 张，同名 "+conflict+" 张，其他 "+error+" 张";
                if(good.isEmpty()){finishTask(report);return;}
                if(trial&&good.size()>6){Collections.shuffle(good);good.subList(6,good.size()).clear();}
                String msg=report+"\n\n本次"+(trial?"试转 ":"转换 ")+good.size()+" 张，质量 "+q+(cut>=0?"，最低节省 "+cut+"%":"")+"。\n输出到所选目录下新建的 ImageShift 文件夹。"+(move?"仅成功写出且校验通过的原片会移动至同级备份文件夹。系统不支持移动时原片保留。":"所有原片留在原处。");
                runOnUiThread(()->{
                    if(cancel||isDestroyed()){lock(false);return;}
                    state.setText(report);
                    new AlertDialog.Builder(this).setTitle("确认"+(trial?"试转":"转换")).setMessage(msg)
                    .setNegativeButton("取消",(a,b)->finishTask("已取消，原片未改动")).setOnCancelListener(a->finishTask("已取消，原片未改动"))
                    .setPositiveButton("开始",(a,b)->worker.execute(()->convert(good,trial,move,q,cut))).show();
                });
            }catch(Exception e){finishTask(why(e));}
        });
    }
    byte[] encode(byte[] d,int q,boolean hdr)throws Exception{
        byte[] ex=reverse?Meta.heicExif(d):Meta.jpegExif(d);
        if(!reverse&&hdr)ex=Meta.mark(ex);
        BitmapFactory.Options opt=new BitmapFactory.Options();opt.inPreferredConfig=Bitmap.Config.ARGB_8888;opt.inMutable=true;
        opt.inPreferredColorSpace=ColorSpace.get(ColorSpace.Named.SRGB);
        Bitmap bm=BitmapFactory.decodeByteArray(d,0,d.length,opt);
        if(bm==null)throw new IOException("解码失败");
        int w=bm.getWidth(),h=bm.getHeight();byte[] result;
        try{
            if(Build.VERSION.SDK_INT>=34&&bm.hasGainmap())bm.setGainmap(null);
            if(reverse){
                ByteArrayOutputStream out=new ByteArrayOutputStream();
                if(!bm.compress(Bitmap.CompressFormat.JPEG,q,out))throw new IOException("JPG 编码失败");
                result=Meta.reverse(out.toByteArray(),ex,d,hdr);
            }else{
                File file=File.createTempFile("sg-",".heic",getCacheDir());
                try{
                    try(HeifWriter writer=new HeifWriter.Builder(file.getAbsolutePath(),w,h,HeifWriter.INPUT_MODE_BITMAP).setQuality(q).setGridEnabled(true).build()){
                        writer.start();
                        if(ex.length>0)writer.addExifData(0,ex,0,ex.length);
                        writer.addBitmap(bm);writer.stop(90000);
                    }
                    result=java.nio.file.Files.readAllBytes(file.toPath());
                    if(hdr)result=Meta.join(result,Meta.forwardTail(d));
                }finally{file.delete();}
            }
        }finally{bm.recycle();}
        if(!Arrays.equals(ex,reverse?Meta.jpegExif(result):Meta.heicExif(result)))throw new IOException("EXIF 校验失败");
        if(hdr){
            Map<String,byte[]> fields=Meta.fields(reverse?Meta.forwardTail(result):result);
            if(!fields.containsKey(Meta.G)||!fields.containsKey(Meta.I))throw new IOException("增益图校验失败");
        }
        Bitmap test=BitmapFactory.decodeByteArray(result,0,result.length);
        if(test==null)throw new IOException("成片回读失败");
        try{if(test.getWidth()!=w||test.getHeight()!=h)throw new IOException("像素尺寸异常");}finally{test.recycle();}
        return result;
    }
    Uri create(Uri parent,String mime,String name)throws Exception{
        Uri u=DocumentsContract.createDocument(getContentResolver(),parent,mime,name);
        if(u==null)throw new IOException("无法创建文件或目录");return u;
    }
    void convert(List<Item> files,boolean trial,boolean move,int q,int cut){
        Uri output=null,bak=null;int ok=0,moved=0,done=0;long old=0,total=0;
        String stamp=new SimpleDateFormat("yyyyMMdd_HHmmss_SSS",Locale.ROOT).format(new Date());
        String dest="ImageShift_"+(trial?"试转_":"")+(reverse?"JPG_":"HEIC_")+stamp;
        for(Item f:files){
            if(cancel)break;
            update((done+1)+" / "+files.size()+"   "+f.name,done,files.size());done++;
            Uri created=null;boolean verified=false;
            try{
                byte[] d=read(f.uri);
                if(inspect(d)!=f.kind)throw new IOException("文件已变化");
                byte[] data=encode(d,q,f.kind==2);
                double diff=100.0*(data.length-d.length)/d.length;
                if(cut>=0&&-diff<cut){showLog(f.name+"  ·  低于门槛，保留");continue;}
                if(cancel)break;
                if(output==null){output=create(dir,Document.MIME_TYPE_DIR,dest);showLog("输出  "+dest);}
                created=create(output,reverse?"image/jpeg":"image/heic",f.name.substring(0,f.name.lastIndexOf('.'))+(reverse?".jpg":".heic"));
                try(OutputStream out=getContentResolver().openOutputStream(created,"w")){out.write(data);}
                if(!same(created,data))throw new IOException("输出文件校验失败");
                verified=true;ok++;old+=d.length;total+=data.length;
                String status="原片保留";
                if(move&&f.canMove&&!cancel&&same(f.uri,d)){
                    try{
                        if(bak==null)bak=create(dir,Document.MIME_TYPE_DIR,"ImageShift_备份_"+stamp);
                        Uri saved=DocumentsContract.moveDocument(getContentResolver(),f.uri,dir,bak);
                        if(saved!=null){moved++;status="已备份";}else status="请核对原片位置";
                    }catch(Exception e){status="移动未确认，请核对原片位置";}
                }
                showLog(f.name+"  ·  "+String.format(Locale.ROOT,reverse?"变化率 %+.2f%%":"节省 %.2f%%",reverse?diff:-diff)+"  ·  "+status);
            }catch(Exception|OutOfMemoryError e){
                if(created!=null&&!verified)try{DocumentsContract.deleteDocument(getContentResolver(),created);}catch(Exception ignored){}
                showLog(f.name+"  ·  未移动  ·  "+why(e));
            }
        }
        update("",done,files.size());
        finishTask((cancel?"已停止":"完成")+"   成功 "+ok+" / "+files.size()+"  ·  已备份 "+moved+" 张"+(old==0?"":String.format(Locale.ROOT,reverse?"\n总体变化率 %+.2f%%":"\n净节省 %.2f MB",reverse?100.0*(total-old)/old:(old-total)/1e6)));
    }
}


