#version 330
uniform sampler2DArray atlas;
uniform vec4 cells; // first two phase slices, phase mix, opacity
in vec2 uv;
out vec4 dst;
void main(){dst=mix(texture(atlas,vec3(uv,cells.x)),texture(atlas,vec3(uv,cells.y)),cells.z)*cells.w;}
