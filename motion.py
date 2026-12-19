from engine import node,media

def motion_graph(d,name):
    wan=d['model']=='Wan Animate 2'
    w,h=d['size']
    ref=media(d.get('character') or d.get('first'))
    frames=round(d['seconds']*16/4)*4+1
    unet='wan_animate_2_distill_int8_convrot.safetensors' if wan else 'wan2.1_14B_SCAIL_2_int8_convrot.safetensors'
    g={
        '1':node('UNETLoader',unet_name=unet,weight_dtype='default'),
        '2':node('CLIPLoader',clip_name='umt5_xxl_fp8_e4m3fn_scaled.safetensors',type='wan',device='default'),
        '3':node('VAELoader',vae_name='Wan2_1_VAE_bf16.safetensors'),
        '4':node('CLIPTextEncode',clip=['2',0],text=d['prompt']),
        '5':node('CLIPTextEncode',clip=['2',0],text='blurry, duplicate limbs, text, motionless'),
        '6':node('LoadImage',image=ref.name),
        '7':node('LoadVideo',file=media(d.get('pose')).name),
        '8':node('GetVideoComponents',video=['7',0]),
        '9':node('CLIPVisionLoader',clip_name='clip_vision_h.safetensors'),
        '10':node('CLIPVisionEncode',clip_vision=['9',0],image=['6',0],crop='center'),
        '11':node('WanAnimate2ToVideo' if wan else 'WanSCAILToVideo',positive=['4',0],negative=['5',0],
            vae=['3',0],width=w,height=h,length=frames,batch_size=1,reference_image=['6',0],
            pose_video=['8',0],clip_vision_output=['10',0],pose_strength=1.0),
        '12':node('ModelSamplingSD3',model=['1',0],shift=5),
        '13':node('KSampler',model=['12',0],positive=['11',0],negative=['11',1],latent_image=['11',2],
            seed=d['seed'],steps=4 if wan else 12,cfg=1 if wan else 4,sampler_name='euler',scheduler='simple',denoise=1),
        '14':node('VAEDecode',samples=['13',0],vae=['3',0]),
        '15':node('CreateVideo',images=['14',0],fps=16),
        '16':node('SaveVideo',video=['15',0],filename_prefix=name,format='mp4',codec='h264')}
    g['11']['inputs']['video_frame_offset']=0
    if wan:
        g['11']['inputs'].update(pose_start_percent=0.,pose_end_percent=1.,reference_image_strength=1.)
    else:
        g['11']['inputs'].update(pose_start=0.,pose_end=1.,previous_frame_count=5)
    if not wan and d.get('mask'):
        g['17']=node('LoadVideo',file=media(d['mask']).name)
        g['18']=node('GetVideoComponents',video=['17',0])
        g['11']['inputs']['pose_video_mask']=['18',0]
    if wan:
        g['17']=node('TrimVideoLatent',samples=['13',0],trim_amount=['11',3])
        g['14']['inputs']['samples']=['17',0]
    return g
