#version 330
// Pixel coordinates throughout the pipeline follow the original PIL canvas (row zero = top).
uniform sampler2D ground, exposed, extra, relief;
uniform float t, lengthSec, light;
uniform int shot;
uniform vec2 anchor, tether;
out vec4 dst;
const vec2 size=vec2(1920.,1080.);
float hash(vec2 p){return fract(sin(dot(p,vec2(41.7,27.1)))*1738.3);}
float pathlight(vec2 q,float x,float top,float bottom,float spread){
    float u=(q.y-top)/(bottom-top);if(u<=0. || u>=1.)return 0.;
    float px=q.x-x, y=q.y-top, s=9.+spread*pow(u,.78), dx=px-(4.+u*7.)*sin(u*18.-.42*t);
    float a=y*(.71-.22*u)+.018*px+.97*sin(.036*px+.075*y-.60*t)-1.13*t;
    float crest=pow(.5+.5*cos(a),6.)*(.25+.75*pow(.5+.5*cos(px*.081+y*.093+.52*t),1.6));
    float occ=1.-texture(relief,q/size).r;
    return exp(-pow(dx/s,2.))*(.13+.87*crest)*min(1.,u*12.)*min(1.,(1.-u)*10.)*occ*occ;
}
void main(){
    vec2 q=gl_FragCoord.xy, uv=q/size;vec3 c=mix(texture(ground,uv).rgb,texture(exposed,uv).rgb,light);
    if(shot==0 || shot==2 || shot==6){
        float h=shot==0?pathlight(q,1060.,785.,968.,94.)*.46:shot==2?pathlight(q,1179.,814.,1028.,68.)*(.69+.18*light):pathlight(q,anchor.x,728.,1052.,74.)*.98;
        c=mix(c,shot==6?vec3(232,225,208)/255.:vec3(247,212,148)/255.,h);
    }
    if(shot==2 && q.y>813. && q.y<880.){
        float u=(q.y-814.)/64.;vec4 s=texture(extra,(q+vec2((.7+2.6*u)*sin(.58*q.y-1.6*t),0.))/size);
        c=c*(1.-s.a)+s.rgb;
    }
    if(shot==3){vec4 glass=texture(extra,uv);if(glass.r>.002){
        float j=round(glass.r*255.)-1.;float seq[7]=float[7](.25,1.55,2.9,3.85,5.9,4.85,7.15);
        float start=4.+seq[int(clamp(j,0.,6.))]*lengthSec*.079;
        float a=smoothstep(start,start+2.6,t)*(.96+.034*cos(t*1.08+j));
        c=mix(c,mix(vec3(249,197,109),vec3(249,181,99),glass.g)/255.,glass.a*a);
    }}
    if(shot==4 && q.y>=tether.y-1. && q.y<=anchor.y+549.){
        vec2 a=anchor+vec2(228,548), b=tether;float s=clamp((a.y-q.y)/(a.y-b.y),0.,1.);
        float tight=12.+9.*(1.-(.67*sin(.63*t-.48)+.33*sin(1.13*t+.55)));
        vec2 c1=vec2(a.x-.31*(a.x-b.x)-tight*.7,a.y-.25*(a.y-b.y)),c2=vec2(b.x+.31*(a.x-b.x)-tight,b.y+.39*(a.y-b.y));
        for(int j=0;j<3;++j){float v=1.-s;float y=v*v*v*a.y+3.*v*v*s*c1.y+3.*v*s*s*c2.y+s*s*s*b.y;float dy=3.*(v*v*(c1.y-a.y)+2.*v*s*(c2.y-c1.y)+s*s*(b.y-c2.y));s=clamp(s-(y-q.y)/dy,0.,1.);}
        float v=1.-s;float x=v*v*v*a.x+3.*v*v*s*c1.x+3.*v*s*s*c2.x+s*s*s*b.x;c=mix(c,vec3(90,95,79)/255.,(1.-smoothstep(.15,1.05,abs(q.x-x)))*(.29+.18*s));
    }
    if(shot==6 && abs(q.x-anchor.x)<160.){
        float u=(q.x-anchor.x+160.)/320.,dy=q.y-anchor.y-24.-8.*sin(u*6.+t*.22)-2.*sin(u*25.+t*.132);
        c=mix(c,vec3(162,166,179)/255.,.48*exp(-dy*dy/82.)*pow(max(0.,sin(3.14159265*u)),1.4));
    }
    if(shot==7){
        if(q.x>1340. && q.y<430.){float tip=pow(clamp((q.y-77.)/238.,0.,1.),1.65),ph=q.x*.0063;
            vec2 offset=tip*vec2(4.1*sin(.82*t+ph)+1.5*sin(1.43*t+.65*ph),.65*sin(.82*t+ph+.6));vec4 s=texture(extra,(q-offset)/size);c=c*(1.-s.a)+s.rgb;}
        float rain=1.-smoothstep(.03,.68,t/lengthSec);if(rain>.001 && q.x>970. && q.y<852.){
            vec2 drift=vec2(q.x+.207*q.y,q.y-t*83.);vec2 cell=floor(drift/vec2(63.,125.));vec2 f=mod(drift,vec2(63.,125.));
            vec2 r=vec2(hash(cell)*54.+4.,hash(cell+53.)*104.+9.);float d=(1.-smoothstep(.16,1.,abs(f.x-r.x)))*(1.-smoothstep(1.,7.,abs(f.y-r.y)));
            c=mix(c,vec3(215,226,222)/255.,d*.29*rain*smoothstep(970.,1160.,q.x));}
    }
    dst=vec4(c,1.);
}
