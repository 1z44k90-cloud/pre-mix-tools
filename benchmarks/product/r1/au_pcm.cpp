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

static float stimulus(double sample) {
  return .35*std::sin(6.283185307179586*392*sample/44100.);
}

static OSStatus source(void*, AudioUnitRenderActionFlags*, const AudioTimeStamp* time,
                       UInt32, UInt32 frames, AudioBufferList* buffers) {
  auto* out = static_cast<float*>(buffers->mBuffers[0].mData);
  for (UInt32 i=0; i<frames; ++i)
    out[i] = stimulus(time->mSampleTime+i);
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
  bool settings_ok = true;
  const float expected[] = {10,100,25,0};
  for (UInt32 id=0; id<4; ++id) {
    AudioUnitParameterValue value{};
    check(AudioUnitGetParameter(au,id,kAudioUnitScope_Global,0,&value));
    std::printf("Parameter %u readback %.4f expected %.4f\n",unsigned(id),value,expected[id]);
    settings_ok &= value == expected[id];
  }
  UInt32 bypass{}, bypass_size=sizeof(bypass);
  const OSStatus bypass_status=AudioUnitGetProperty(au,kAudioUnitProperty_BypassEffect,
      kAudioUnitScope_Global,0,&bypass,&bypass_size);
  std::printf("Host bypass status %d value %u\n",int(bypass_status),unsigned(bypass));
  if (bypass_status == noErr) settings_ok &= bypass == 0;
  for (auto scope : {kAudioUnitScope_Input,kAudioUnitScope_Output}) {
    AudioStreamBasicDescription actual{};
    UInt32 bytes=sizeof(actual);
    check(AudioUnitGetProperty(au,kAudioUnitProperty_StreamFormat,scope,0,&actual,&bytes));
    std::printf("Scope %u rate %.1f channels %u flags %u\n",unsigned(scope),
                actual.mSampleRate,unsigned(actual.mChannelsPerFrame),unsigned(actual.mFormatFlags));
    settings_ok &= actual.mSampleRate == 44100. && actual.mChannelsPerFrame == 1 &&
                   actual.mFormatID == kAudioFormatLinearPCM &&
                   (actual.mFormatFlags & kAudioFormatFlagIsFloat) && actual.mBytesPerFrame == sizeof(float);
  }
  if (!settings_ok) return 2;
  unsigned redirected=0;
  std::vector<float> pcm(88200);
  for (UInt32 pos=0; pos<pcm.size();) {
    UInt32 n=std::min<UInt32>(64,pcm.size()-pos);
    AudioTimeStamp ts{}; ts.mFlags=kAudioTimeStampSampleTimeValid; ts.mSampleTime=pos;
    AudioBufferList out{1,{{1,n*4,pcm.data()+pos}}};
    AudioUnitRenderActionFlags flags=0;
    check(AudioUnitRender(au,&flags,&ts,0,n,&out));
    if (out.mNumberBuffers!=1 || out.mBuffers[0].mNumberChannels!=1 ||
        out.mBuffers[0].mDataByteSize!=n*sizeof(float) || !out.mBuffers[0].mData) return 3;
    auto* returned=static_cast<const float*>(out.mBuffers[0].mData);
    if (returned != pcm.data()+pos) {
      ++redirected;
      std::copy_n(returned,n,pcm.data()+pos);
    }
    pos+=n;
  }
  double immediate=0., delayed=0.;
  for (int i=44100; i<88200; ++i) {
    immediate=std::max(immediate,std::abs(double(pcm[i])-stimulus(i)));
    delayed=std::max(delayed,std::abs(double(pcm[i])-stimulus(i-1602)));
  }
  std::printf("Redirected blocks %u; max dry null immediate %.9g delayed %.9g FS\n",
              redirected,immediate,delayed);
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
