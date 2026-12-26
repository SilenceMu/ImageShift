#include <jni.h>
__attribute__((visibility("default"))) jint Java_cn_shiguang_local_Main_flags(JNIEnv *env,jclass cl,jbyteArray bytes) {
    int n=(*env)->GetArrayLength(env,bytes),r=0;
    const unsigned char *p=(*env)->GetPrimitiveArrayCritical(env,bytes,0);
    if (!p) return -1;
    const char *keys[]={"mpvd","MotionPhoto","MicroVideo","live.subVideo","ftypisom","ftypmp4","ftypqt ","ftypiso","hdrgm","GainMap","local.uhdr.gainmap"};
    for(int i=0;i+4<=n;i++){
        if(p[i]!='m'&&p[i]!='M'&&p[i]!='l'&&p[i]!='f'&&p[i]!='h'&&p[i]!='G')continue;
        for(int k=0;k<11;k++){
            if(i==4 && k>=4 && k<=7)continue;
            int j=0;while(keys[k][j]&&i+j<n&&p[i+j]==keys[k][j])j++;
            if(!keys[k][j])r|=k<8?1:2;
        }
    }
    (*env)->ReleasePrimitiveArrayCritical(env,bytes,(void*)p,JNI_ABORT);
    return r;
}
