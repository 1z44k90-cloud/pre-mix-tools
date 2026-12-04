// Exercise the installed component through AUv2, without Logic or a device.
#include <AudioToolbox/AudioToolbox.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

static void check(OSStatus status) {
  if (status) { std::fprintf(stderr,"AU status %d\n",int(status)); std::exit(1); }
}

static OSStatus source(void*, AudioUnitRenderActionFlags*, const AudioTimeStamp* time,
                       UInt32, UInt32 frames, AudioBufferList* buffers) {
  auto* out = static_cast<float*>(buffers->mBuffers[0].mData);
  for (UInt32 i=0; i<frames; ++i)
    out[i] = .35*std::sin(6.283185307179586*392*(time->mSampleTime+i)/44100.);
  return noErr;
}

int main() {
  AudioComponentDescription desc{kAudioUnitType_Effect,'Prx1','Pmxt',0,0};
  AudioComponent component = AudioComponentFindNext(nullptr,&desc);
  if (!component) return 1;
  AudioUnit au{};
  check(AudioComponentInstanceNew(component,&au));
  AudioStreamBasicDescription format{44100.,kAudioFormatLinearPCM,
    kAudioFormatFlagsNativeFloatPacked | kAudioFormatFlagIsNonInterleaved,4,1,4,1,32,0};
  for (auto scope : {kAudioUnitScope_Input,kAudioUnitScope_Output})
    check(AudioUnitSetProperty(au,kAudioUnitProperty_StreamFormat,scope,0,&format,sizeof(format)));
  AURenderCallbackStruct callback{source,nullptr};
  check(AudioUnitSetProperty(au,kAudioUnitProperty_SetRenderCallback,kAudioUnitScope_Input,
                             0,&callback,sizeof(callback)));
  check(AudioUnitInitialize(au));
  double latency{};
  UInt32 size=sizeof(latency);
  check(AudioUnitGetProperty(au,kAudioUnitProperty_Latency,kAudioUnitScope_Global,0,&latency,&size));
  check(AudioUnitSetParameter(au,0,kAudioUnitScope_Global,0,10,0)); // A
  check(AudioUnitSetParameter(au,1,kAudioUnitScope_Global,0,100,0));
  check(AudioUnitSetParameter(au,2,kAudioUnitScope_Global,0,25,0));
  std::vector<float> pcm(88200);
  for (UInt32 pos=0; pos<pcm.size();) {
    UInt32 n=std::min<UInt32>(64,pcm.size()-pos);
    AudioTimeStamp ts{}; ts.mFlags=kAudioTimeStampSampleTimeValid; ts.mSampleTime=pos;
    AudioBufferList out{1,{{1,n*4,pcm.data()+pos}}};
    AudioUnitRenderActionFlags flags=0;
    check(AudioUnitRender(au,&flags,&ts,0,n,&out));
    pos+=n;
  }
  double first=0., last=0.;
  int count=0;
  for (int i=44100; i<88199; ++i) if (pcm[i]<=0 && pcm[i+1]>0) {
    last=i-pcm[i]/(pcm[i+1]-pcm[i]);
    if (!count++) first=last;
  }
  double hz=44100.*(count-1)/(last-first);
  std::printf("AU PCM %.8f Hz; AU latency %.3f samples at 44100 Hz\n",hz,latency*44100.);
  check(AudioUnitUninitialize(au));
  check(AudioComponentInstanceDispose(au));
  return count>1 && std::abs(latency*44100.-1602)<.01 && std::abs(1200*std::log2(hz/440.))<=5 ? 0 : 1;
}
