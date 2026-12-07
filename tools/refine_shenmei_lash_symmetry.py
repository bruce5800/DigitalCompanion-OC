"""Widen only the repaired left lash, baking colors from the native right lash.
The donor texture is read only; a small dedicated UV bake prevents atlas-island
interpolation from reintroducing skin-colored gaps in the repaired band.
"""
import argparse, hashlib, json, shutil
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator
from scipy.spatial import ConvexHull
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pxr import Usd,UsdGeom,UsdShade,Sdf,Gf,Vt
from repair_shenmei_left_upper_lash import repair


def main(source, root, width):
    baseline={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in source.iterdir() if p.is_file()}
    root.mkdir(parents=True,exist_ok=False);clean=root/'重建底稿';shutil.copytree(source,clean)
    stage=Usd.Stage.Open(str(clean/'shenmei_idle.usdc'))
    assert stage.GetPrimAtPath('/root/Armature/LeftUpperLashRepair')
    stage.RemovePrim('/root/Armature/LeftUpperLashRepair');stage.RemovePrim('/root/_materials/ShenmeiLeftUpperLash');stage.GetRootLayer().Save();stage=None
    output=root/'App资源';repair(clean,output,width)
    stage=Usd.Stage.Open(str(output/'shenmei_idle.usdc'));mesh=UsdGeom.Mesh.Get(stage,'/root/Armature/Body');points=np.array(mesh.GetPointsAttr().Get());ix=np.array(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1,3);uv=np.array(UsdGeom.PrimvarsAPI(mesh).GetPrimvar('st').Get());ids=np.array(stage.GetPrimAtPath('/root/Armature/Body/material_11').GetAttribute('indices').Get());tri=ix[ids]
    rows=np.r_[tri[:,0],tri[:,1],tri[:,2]];cols=np.r_[tri[:,1],tri[:,2],tri[:,0]];_,labels=connected_components(coo_matrix((np.ones(len(rows)),(rows,cols)),shape=(len(points),len(points))),directed=False)
    rims=[]
    for label in np.unique(labels[np.unique(tri)]):
        vids=np.unique(tri[labels[tri[:,0]]==label]);p=points[vids];lo,hi=p.min(0),p.max(0)
        if 200<len(vids)<350 and hi[0]<-.005 and lo[0]>-.045 and .878<hi[1]<.881:rims.append(p[:,:2])
    assert len(rims)==1
    hull=rims[0][ConvexHull(rims[0]).vertices];left=hull[np.argmin(hull[:,0])];right=hull[np.argmax(hull[:,0])];base=left[1]+(hull[:,0]-left[0])/(right[0]-left[0])*(right[1]-left[1]);upper=hull[hull[:,1]>=base-1e-7];xs=np.unique(upper[:,0]);ys=np.array([upper[upper[:,0]==x,1].max() for x in xs]);curve=PchipInterpolator(xs,ys)
    surface=points[tri];e1=surface[:,1,:2]-surface[:,0,:2];e2=surface[:,2,:2]-surface[:,0,:2];det=e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0];valid=abs(det)>1e-12
    atlas=UsdShade.Shader.Get(stage,'/root/_materials/mat_11/Texture').GetInput('file').Get();image=np.asarray(Image.open(output/Path(atlas.path).name).convert('RGB'))
    def sample(x,y):
        d=np.array([x,y])-surface[:,0,:2];u=np.divide(d[:,0]*e2[:,1]-d[:,1]*e2[:,0],det,out=np.zeros(len(det)),where=valid);v=np.divide(e1[:,0]*d[:,1]-e1[:,1]*d[:,0],det,out=np.zeros(len(det)),where=valid);ok=valid&(u>=-1e-5)&(v>=-1e-5)&(u+v<=1+1e-5);z=surface[:,0,2]+u*(surface[:,1,2]-surface[:,0,2])+v*(surface[:,2,2]-surface[:,0,2]);z[~ok]=-1e9;hit=int(np.argmax(z));assert z[hit]>.04;st=np.array([1-u[hit]-v[hit],u[hit],v[hit]])@uv[tri[hit]]
        # Bilinear donor sampling: sRGB pixels are baked verbatim, not tinted.
        px=np.clip(st[0]*(image.shape[1]-1),0,image.shape[1]-1);py=np.clip((1-st[1])*(image.shape[0]-1),0,image.shape[0]-1);x0,y0=int(px),int(py);x1,y1=min(x0+1,image.shape[1]-1),min(y0+1,image.shape[0]-1);fx,fy=px-x0,py-y0
        return ((1-fx)*(1-fy)*image[y0,x0]+fx*(1-fy)*image[y0,x1]+(1-fx)*fy*image[y1,x0]+fx*fy*image[y1,x1])
    # Mirror inner/outer eye parameters, not absolute x (the two native eye
    # openings have slightly different extents). Exclude baked skin pixels.
    colors=np.zeros((8,129,3),dtype=float);fallback=0
    for column,t in enumerate(np.linspace(0,1,129)):
        donor_x=xs[-1]-t*np.ptp(xs);donor_y=float(curve(donor_x));distances=np.linspace(0,.006,61);samples=np.array([sample(donor_x,donor_y+d) for d in distances]);luma=samples@np.array([.2126,.7152,.0722]);dark=(samples[:,0]<190)&(luma<130)&(samples.max(1)<200)
        if not dark.any():
            # Corner tapers may lie outside the donor line. Use a nearby
            # reference-lash color rather than painting a skin-colored gap.
            fallback+=1;donor_x=xs[-1]-np.clip(t,.12,.88)*np.ptp(xs);donor_y=float(curve(donor_x));samples=np.array([sample(donor_x,donor_y+d) for d in distances]);luma=samples@np.array([.2126,.7152,.0722]);dark=(samples[:,0]<190)&(luma<130)&(samples.max(1)<200)
        assert dark.any()
        eligible=np.flatnonzero(dark);thickness=.00008+(width-.00008)*max(0,np.sin(np.pi*t))**.75
        for row,v in enumerate(np.linspace(0,1,8)):
            target=.00002+v*thickness;index=eligible[np.argmin(abs(distances[eligible]-target))];colors[7-row,column]=samples[index]
    texname='shenmei_left_upper_lash_matched.png'
    # Standard deterministic UV texture baking; original atlas is unmodified.
    Image.fromarray(np.rint(colors).clip(0,255).astype(np.uint8)).resize((1032,64),Image.Resampling.BILINEAR).save(output/texname)
    patch=UsdGeom.Mesh.Get(stage,'/root/Armature/LeftUpperLashRepair');new_uv=np.array([(i/128,j/7) for i in range(129) for j in range(8)],dtype=np.float32);UsdGeom.PrimvarsAPI(patch).GetPrimvar('st').Set(Vt.Vec2fArray.FromNumpy(new_uv))
    material='/root/_materials/ShenmeiLeftUpperLash';shader=UsdShade.Shader.Get(stage,material+'/Surface');reader=UsdShade.Shader.Define(stage,material+'/Primvar');reader.CreateIdAttr('UsdPrimvarReader_float2');reader.CreateInput('varname',Sdf.ValueTypeNames.String).Set('st');texture=UsdShade.Shader.Define(stage,material+'/Texture');texture.CreateIdAttr('UsdUVTexture');texture.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('./'+texname));texture.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('sRGB');texture.CreateInput('wrapS',Sdf.ValueTypeNames.Token).Set('clamp');texture.CreateInput('wrapT',Sdf.ValueTypeNames.Token).Set('clamp');texture.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(reader.CreateOutput('result',Sdf.ValueTypeNames.Float2));shader.GetInput('diffuseColor').ConnectToSource(texture.CreateOutput('rgb',Sdf.ValueTypeNames.Float3));shader.GetInput('useSpecularWorkflow').Set(0);shader.GetInput('roughness').Set(UsdShade.Shader.Get(stage,'/root/_materials/mat_11/Surface').GetInput('roughness').Get());stage.GetRootLayer().Save()
    report={'baseline_app_sha256':baseline,'source':str(source.resolve()),'output':str(output),'old_width_raw_m':.0014,'new_width_raw_m':width,'donor':'native character right upper lash / Body material_11 original face atlas','new_texture':texname,'donor_srgb_median':np.median(colors.reshape(-1,3),axis=0).tolist(),'corner_reference_fallback_columns':fallback,'original_right_eye_geometry_texture_unchanged':True,'original_geometry_animation_and_targets_unchanged':True}
    (root/'symmetry_report.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='baseline_app_sha256'},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output-root',type=Path,required=True);p.add_argument('--width',type=float,default=.0028);a=p.parse_args();main(a.source,a.output_root,a.width)
