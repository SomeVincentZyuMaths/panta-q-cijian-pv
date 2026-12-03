#version 330
// Four output bytes per fragment; native top-first I420, BT.709 limited range, 2x2 chroma averaging.
uniform sampler2D image;
out vec4 dst;
float value(int idx){int y=idx/1920,x=idx%1920;const vec3 l=vec3(.2126,.7152,.0722);
    if(y<1080)return (16.+219.*dot(texelFetch(image,ivec2(x,y),0).rgb,l))/255.;
    int k=idx-1920*1080;bool cb=k<960*540;k=k%(960*540);ivec2 uv=ivec2(k%960,k/960);
    vec3 c=texture(image,(vec2(uv)*2.+1.)/vec2(1920,1080)).rgb;float lum=dot(c,l);
    return (128.+224.*(cb?(c.b-lum)/1.8556:(c.r-lum)/1.5748))/255.;}
void main(){int k=(int(gl_FragCoord.y)*480+int(gl_FragCoord.x))*4;dst=vec4(value(k),value(k+1),value(k+2),value(k+3));}
