"""H3 Studio two-pass ComfyUI adapter for joint audio/video latents."""
from pathlib import Path
from uuid import uuid4
import re

import folder_paths
from comfy.nested_tensor import NestedTensor
from safetensors.torch import load_file, save_file


def location(name):
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}(\.safetensors)?',name):
        raise ValueError('Use an ASCII filename without folders or extra extensions.')
    root=Path(folder_paths.get_input_directory()).resolve()
    root.mkdir(parents=True,exist_ok=True)
    path=root/(name.removesuffix('.safetensors')+'.safetensors')
    if path.is_symlink() or path.resolve().parent!=root:
        raise ValueError('Invalid latent path')
    return path


class H3SaveLatentAV:
    CATEGORY='H3Split'
    OUTPUT_NODE=True
    FUNCTION='save'
    RETURN_TYPES=('STRING',)
    RETURN_NAMES=('latent_path',)

    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{'av_latent':('LATENT',),'filename':('STRING',{'default':'h3_studio_fox'})}}

    def save(self,av_latent,filename):
        target=location(filename)
        sample=av_latent['samples']
        if not getattr(sample,'is_nested',False):
            raise ValueError('H3 requires joint video and audio latents.')
        video,audio=sample.unbind()
        tmp=target.with_suffix('.'+uuid4().hex+'.tmp')
        save_file({'video':video.detach().cpu().contiguous(),'audio':audio.detach().cpu().contiguous()},
                  str(tmp),metadata={'format':'h3_av'})
        tmp.replace(target)
        return (str(target),)


class H3LoadLatentAV:
    CATEGORY='H3Split'
    FUNCTION='load'
    RETURN_TYPES=('LATENT',)
    RETURN_NAMES=('av_latent',)

    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{'latent_file':('STRING',{'default':'h3_studio_fox.safetensors'})}}

    @classmethod
    def IS_CHANGED(cls,latent_file):
        return location(latent_file).stat().st_mtime_ns

    def load(self,latent_file):
        data=load_file(str(location(latent_file)),device='cpu')
        return ({'samples':NestedTensor((data['video'],data['audio']))},)


NODE_CLASS_MAPPINGS={'H3SaveLatentAV':H3SaveLatentAV,'H3LoadLatentAV':H3LoadLatentAV}
