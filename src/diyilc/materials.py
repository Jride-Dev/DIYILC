"""Lightweight reusable surface presets; finish defaults are visual, not material certification."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Material:
    id: str
    base_color: str
    metallic: float
    roughness: float
    specular: float=.5
    texture_reference: str | None=None

MATERIALS={m.id:m for m in (
    Material('cloth','#c9c1ad',0,.94),Material('silicone','#4678ae',0,.8),Material('braid','#b8c2c6',.95,.48),
    Material('nickel','#b8b9b2',1,.28),Material('chrome','#c8d0d5',1,.12),Material('gold','#d2ae54',1,.24),
    Material('copper','#bb784d',1,.34),Material('tinned_copper','#b8c2c6',.9,.32),Material('brass','#b79b58',1,.36),
    Material('plastic','#30343a',0,.48),Material('ceramic','#c3aa7a',0,.6),Material('phenolic','#603d28',0,.72),
    Material('pvc','#414950',0,.44),Material('rubber','#24282b',0,.85),Material('epoxy','#a52b24',0,.3),
    Material('steel','#7e858b',.85,.42),Material('abs','#202327',0,.55),Material('bobbin_plastic','#26282b',0,.52),Material('polyester_film','#bc9f65',0,.6),Material('pickup_black','#22262c',0,.27),Material('solder','#a5b1b7',.85,.38))}

def linear_color(color):
    values=[int(color[i:i+2],16)/255 for i in (1,3,5)]
    return tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in values)


def apply_material(actor,material_id,color=None,advanced=True):
    material=MATERIALS[material_id];prop=actor.GetProperty()
    value=color or material.base_color
    prop.SetColor(*(int(value[i:i+2],16)/255 for i in (1,3,5)))
    prop.SetSpecular(material.specular);prop.SetSpecularPower(max(2,80*(1-material.roughness)))
    prop.SetAmbient(.12);prop.SetDiffuse(.85);prop.EdgeVisibilityOff()
    if advanced and hasattr(prop,'SetMetallic'):
        prop.SetColor(*linear_color(value))
        prop.SetInterpolationToPBR();prop.SetMetallic(material.metallic);prop.SetRoughness(material.roughness)
    else:prop.SetInterpolationToPhong()
    return material



def studio_environment(renderer):
    """Tiny procedural lighting map; no photographic textures or external assets."""
    from vtkmodules.vtkCommonDataModel import vtkImageData
    from vtkmodules.vtkCommonCore import vtkFloatArray
    from vtkmodules.vtkRenderingCore import vtkTexture
    import math
    image=vtkImageData();image.SetDimensions(128,64,1)
    pixels=vtkFloatArray();pixels.SetNumberOfComponents(3);pixels.SetNumberOfTuples(128*64)
    for y in range(64):
        for x in range(128):
            light=.32+.25*math.sin(math.pi*y/63)
            for cx,cy in ((24,28),(92,38)):
                light+=2*math.exp(-((x-cx)/12)**2-((y-cy)/18)**2)
            pixels.SetTuple3(y*128+x,light*.95,light*.98,light)
    image.GetPointData().SetScalars(pixels);texture=vtkTexture();texture.SetInputData(image);texture.SetColorModeToDirectScalars();texture.InterpolateOn();texture.MipmapOn()
    renderer.SetEnvironmentTexture(texture);renderer.UseImageBasedLightingOn()
    return texture
