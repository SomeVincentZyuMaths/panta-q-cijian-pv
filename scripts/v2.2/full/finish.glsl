#version 330
uniform sampler2D world, fields, noiseMap, paper, lettering, wordmap;
uniform float t, u, clockMs, strength, letterGain, showInk, wordY, wordH;
uniform int shot, penCount;
uniform vec3 move;
uniform vec4 pens[8]; // left, right, opacity, row
out vec4 dst;
const vec2 size=vec2(1920,1080);
void main(){
    vec2 q=gl_FragCoord.xy,uv=q/size;float ph=float(shot)*.71;vec3 field=texture(fields,uv).rgb;float dep=field.r;
    float z=1.017+move.z*((shot%3==2)?1.-u:u),cx=1920.*(.62+.025*sin(float(shot)));
    vec2 shift=(q-vec2(cx,1080.*.51))*(1./z-1.)+(u-.5)*move.xy*(vec2(.55,.57)+dep);
    shift+=dep*vec2(2.05*sin(.38*t+ph+uv.y*3.),2.15*cos(.34*t+ph+uv.x*4.));
    shift+=field.g*vec2(1.4*sin(uv.y*95.+uv.x*8.-t*1.36)+.65*sin(uv.y*151.+t*1.05),.83*sin(uv.y*78.+uv.x*7.5-t*1.19));
    vec3 col=texture(world,(q+shift)/size).rgb;vec2 adv=vec2(3.8*sin(.23*t+ph),-1.6*cos(.27*t+ph))/vec2(241,136);
    float fog=field.b*smoothstep(-.7,1.4,texture(noiseMap,uv-adv).g+.14*texture(noiseMap,uv).r)*(.080+.023*cos(.37*t+ph));
    col=mix(col,vec3(222,230,228)/255.,fog);col=mix(texture(paper,uv).rgb,col,strength);
    vec4 fix=texture(lettering,uv);col=mix(col,fix.rgb,fix.a*(q.y<160.?1.:strength*letterGain));
    vec2 p=q-vec2(118.,wordY);
    if(showInk>.0005 && p.x>=0. && p.x<864. && p.y>=0. && p.y<wordH){
        vec4 w=texelFetch(wordmap,ivec2(p),0);float len=max(1.,w.y-w.x),wick=min(46.,.15*len);
        float attack=min(min(162.,max(86.,.23*len+58.)),max(28.,len*.68)),release=min(198.,max(115.,len*.17+102.));
        float enter=smoothstep(0.,attack,clockMs-w.x-wick*w.z),wet=enter*(1.-smoothstep(0.,release,clockMs-w.y-.3*wick*w.z));
        vec3 dry=mix(vec3(86,102,104),vec3(36,63,65),enter);
        col=mix(col,mix(dry,vec3(164,66,43),wet)/255.,w.a*showInk);
        for(int k=0;k<penCount;++k){vec4 pen=pens[k];float width=max(.1,pen.y-pen.x),s=clamp((p.x-pen.x)/width,0.,1.);
            float cap=smoothstep(0.,2.1,p.x-pen.x+1.)*smoothstep(0.,2.7,pen.y-p.x+1.);
            float arc=.36*sin(3.14159265*s)-.12*s,rad=.39+.73*pow(max(0.,sin(3.14159265*s)),.68);
            float a=clamp(rad+.5-abs(p.y-(56.65+61.*pen.w)-arc),0.,1.)*cap*.78*pen.z*showInk;
            col=mix(col,vec3(160,77,55)/255.,a);}
    }
    dst=vec4(col,1.);
}
