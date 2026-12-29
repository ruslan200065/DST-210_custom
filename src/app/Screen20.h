#pragma once
#include <stdint.h>
#include <string.h>

// One bit per pixel. The LCD retains the last complete frame during upload.
namespace Screen20 {
struct Frame {
    uint8_t bits[1920];
    int32_t sequence;
    uint8_t next;
    bool ready,visible;
    uint32_t last;
    void reset(){next=0;ready=visible=false;}
    bool part(int32_t id,int index,const char* data){
        if(ready || index<0 || index>=20 || id<=0)return false;
        if(!index){next=0;sequence=id;}
        if(next!=index || sequence!=id || strlen(data)!=128)return false;
        const char* alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        uint32_t v=0;
        uint8_t* out=bits+index*96;
        for(int i=0;i<128;i++){
            const char* p=strchr(alphabet,data[i]);
            if(!p)return false;
            v=(v<<6)|uint32_t(p-alphabet);
            if((i&3)==3){*out++=v>>16;*out++=v>>8;*out++=v;}
        }
        next++;
        return true;
    }
    bool commit(int32_t id,int32_t expected,uint32_t now){
        if(next!=20 || sequence!=id || ready)return false;
        next=0;
        uint32_t crc=0xffffffffu;
        for(uint8_t b:bits){
            crc^=b;
            for(int j=0;j<8;j++)crc=(crc>>1)^((crc&1)?0xedb88320u:0);
        }
        if(int32_t((~crc)&0x7fffffffu)!=expected)return false;
        ready=true;last=now;
        return true;
    }
};
}
