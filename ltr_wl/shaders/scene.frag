#version 330 core

in vec2 v_uv;
out vec4 frag_color;

uniform float u_time;
uniform float u_seed;
uniform float u_chaos;
uniform float u_chaos_clock;
uniform float u_hue;
uniform float u_rot_cos;
uniform float u_rot_sin;
uniform vec2 u_resolution;
uniform float u_flash;

// --- hash-based noise (no textures needed at 128x128) ---

float hash(vec3 p) {
    p = fract(p * vec3(443.897, 441.423, 437.195));
    p += dot(p, p.yzx + 19.19);
    return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);  // smoothstep

    return mix(
        mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x),
            mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
        mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x),
            mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y),
        f.z
    );
}

float fbm(vec3 p, int octaves) {
    float value = 0.0;
    float amp = 0.5;
    float freq = 1.0;
    for (int i = 0; i < octaves; i++) {
        value += amp * noise(p * freq);
        freq *= 2.17;
        amp *= 0.5;
    }
    return value;
}

// --- SDF primitives ---

float sdSphere(vec3 p, float r) {
    return length(p) - r;
}

float sdTorus(vec3 p, vec2 t) {
    vec2 q = vec2(length(p.xz) - t.x, p.y);
    return length(q) - t.y;
}

// --- HSV to RGB ---

vec3 hsv2rgb(vec3 c) {
    vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0/3.0, 1.0/3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}

// --- Neon palette (thisisnotavirus-inspired) ---
// NOTE: palette duplicated in glyph.frag -- GLSL has no #include; keep in sync

vec3 neon_palette(float t) {
    // cyan, magenta, lime, gold, blue-violet
    vec3 c0 = vec3(0.0, 1.0, 1.0);
    vec3 c1 = vec3(1.0, 0.0, 1.0);
    vec3 c2 = vec3(0.8, 1.0, 0.0);
    vec3 c3 = vec3(1.0, 0.843, 0.0);
    vec3 c4 = vec3(0.541, 0.169, 0.886);

    float idx = fract(t) * 5.0;
    int i0 = int(floor(idx));
    float f = fract(idx);

    if (i0 == 0) return mix(c0, c1, f);
    if (i0 == 1) return mix(c1, c2, f);
    if (i0 == 2) return mix(c2, c3, f);
    if (i0 == 3) return mix(c3, c4, f);
    return mix(c4, c0, f);
}

// --- raymarching ---

float map(vec3 p) {
    float t = u_time;
    float s = u_seed;

    // Rotate space (cos/sin precomputed on CPU as u_rot_cos, u_rot_sin)
    mat2 rot = mat2(u_rot_cos, -u_rot_sin, u_rot_sin, u_rot_cos);
    p.xz *= rot;
    p.xy *= rot;

    // FBM displacement: base 0.15 ensures visible distortion before chaos ramps;
    // compound escalation via chaos * (1 + chaos_clock * 2)
    float n = fbm(p * 2.0 + vec3(s, t * 0.3, s * 0.7), 2)
              * (0.15 + u_chaos * (1.0 + u_chaos_clock * 2.0));

    // Combine primitives
    float d1 = sdSphere(p, 0.8 + 0.2 * sin(t * 1.3)) + n * 0.4;
    float d2 = sdTorus(p, vec2(0.6 + 0.1 * sin(t * 0.9), 0.15 + 0.05 * sin(t * 2.1))) + n * 0.3;

    return min(d1, d2);
}

vec3 calcNormal(vec3 p) {
    // Forward differences with base term dropped: since d ~ 0 at the
    // hit surface, map(p+e) - map(p) ~ map(p+e).  Only 3 map() calls
    // vs. 4 for standard forward differences (or 6 for central).
    const float e = 0.01;
    return normalize(vec3(
        map(p + vec3(e, 0, 0)),
        map(p + vec3(0, e, 0)),
        map(p + vec3(0, 0, e))
    ));
}

// --- Setup orbiting camera ---

struct Camera {
    vec3 ro;
    vec3 right;
    vec3 up;
    vec3 fwd;
};

Camera setupCamera() {
    float wobble_freq = 0.4 * (1.0 + u_chaos_clock);
    float ct = u_time * wobble_freq;
    float orbit_scale = 1.0 + u_chaos_clock * 0.5;
    vec3 ro = vec3(
        2.0 * orbit_scale * sin(ct + u_seed),
        1.0 * orbit_scale * sin(ct * 0.7),
        2.0 * orbit_scale * cos(ct)
    );
    vec3 fwd = normalize(-ro);
    vec3 right = normalize(cross(vec3(0, 1, 0), fwd));
    vec3 up = cross(fwd, right);
    return Camera(ro, right, up, fwd);
}

// --- Convert screen UV to clip-space UV with band displacement ---

// Base transform without band displacement (for CA offsets)
vec2 screenToClipBase(vec2 screen_uv) {
    vec2 uv = (screen_uv * 2.0 - 1.0);
    uv.x *= u_resolution.x / u_resolution.y;
    return uv;
}

// Compute band shift once at center UV, apply to all CA channels
float computeBandShift(vec2 clip_uv) {
    float band_height = 0.1 + 0.05 * sin(u_time * 0.3 + u_seed);
    float band_id = floor(clip_uv.y / band_height);
    float band_active = step(0.7 - u_chaos_clock * 0.5,
                             hash(vec3(band_id, floor(u_time * 4.0), u_seed)));
    return (hash(vec3(band_id, floor(u_time * 8.0), u_seed * 2.0)) - 0.5)
           * 0.15 * u_chaos_clock * band_active;
}

// --- March a ray, return (hit_distance, hit_flag) ---

vec2 marchRay(Camera cam, vec2 uv) {
    vec3 rd = normalize(cam.fwd + uv.x * cam.right + uv.y * cam.up);
    float t = 0.0;
    float d;
    // Adaptive step budget: fewer iterations when chaos is low (scene is simpler)
    for (int i = 0; i < 48; i++) {
        if (i >= 24 && u_chaos_clock < 0.15) break;
        if (i >= 32 && u_chaos_clock < 0.5) break;
        vec3 p = cam.ro + rd * t;
        d = map(p);
        if (d < 0.01) return vec2(t, 1.0);
        if (t > 10.0) break;
        t += d;
    }
    return vec2(t, 0.0);
}

// --- Geometry result (computed once, reused for chromatic aberration) ---

struct Geometry {
    vec3 p;       // hit position
    vec3 n;       // surface normal
    vec3 rd;      // ray direction
    float diff;   // diffuse lighting
    float spec;   // specular highlight
    float ao;     // ambient occlusion
    float hue_noise; // FBM-based hue variation at hit point
};

Geometry computeGeometry(Camera cam, vec2 uv, float t_hit) {
    Geometry g;
    g.rd = normalize(cam.fwd + uv.x * cam.right + uv.y * cam.up);
    g.p = cam.ro + g.rd * t_hit;
    g.n = calcNormal(g.p);

    vec3 light = normalize(vec3(sin(u_time), 1.0, cos(u_time * 0.7)));
    g.diff = max(dot(g.n, light), 0.0);
    g.spec = pow(max(dot(reflect(-light, g.n), -g.rd), 0.0), 16.0);
    float shared_noise = noise(g.p * 3.5 + vec3(u_seed, 0.0, 0.0));
    g.ao = 0.5 + 0.5 * shared_noise;
    g.hue_noise = shared_noise * 0.5;

    return g;
}

// --- Apply color using precomputed geometry (cheap, called per CA channel) ---

vec3 applyHitColor(Geometry g, vec2 uv, vec2 screen_uv, float t_hit) {
    float hue_val = fract(u_hue / 6.2832 + g.hue_noise + t_hit * 0.1
                          + u_chaos_clock * 0.3);
    vec3 hsv_col = hsv2rgb(vec3(hue_val, 0.8 + u_chaos_clock * 0.2, 0.95));

    vec3 neon_col = neon_palette(hue_val + u_chaos_clock * 0.5);
    vec3 col = mix(hsv_col, neon_col, u_chaos_clock * 0.6);

    col *= (g.diff * 0.7 + 0.3) * g.ao;
    col += g.spec * vec3(1.0, 0.9, 0.8) * 0.5;

    // Jitter / post distortion (escalates with chaos)
    float jitter_amp = 0.03 * (1.0 + u_chaos_clock * 3.0);
    col += jitter_amp * sin(vec3(uv.x * 50.0 + u_time * 10.0,
                                 uv.y * 60.0 - u_time * 8.0,
                                 (uv.x + uv.y) * 40.0));

    // Vignette
    float vig = 1.0 - 0.25 * length(screen_uv - 0.5);
    col *= vig;

    return col;
}

// --- Background shading (miss path) ---

vec3 shadeBackground(vec2 uv, vec2 screen_uv) {
    float bg_noise = fbm(vec3(uv * 3.0, u_time * 0.2 + u_seed), 1);

    // Concentric corruption rings
    float dist = length(uv);
    float ring = sin(dist * 20.0 - u_time * 3.0 + bg_noise * 6.0) * 0.5 + 0.5;
    ring *= smoothstep(0.0, 0.3, u_chaos_clock);

    // Energy veins
    float vein = smoothstep(0.48, 0.5, bg_noise + 0.1 * sin(u_time * 2.0));
    vein *= u_chaos_clock;

    float hue_bg = fract(u_hue / 6.2832 + 0.5 + ring * 0.3);
    vec3 col = hsv2rgb(vec3(hue_bg, 0.9, 0.05 + bg_noise * 0.3 + ring * 0.15));

    // Additive neon glow from corruption
    col += neon_palette(hue_bg + u_time * 0.1) * vein * 0.3;
    col += vec3(0.0, 1.0, 1.0) * ring * 0.05;

    // Vignette
    float vig = 1.0 - 0.25 * length(screen_uv - 0.5);
    col *= vig;

    return col;
}

void main() {
    Camera cam = setupCamera();

    // Compute band shift once, reuse for all CA channels
    vec2 uv_base = screenToClipBase(v_uv);
    float band_shift = computeBandShift(uv_base);
    vec2 uv_center = uv_base + vec2(band_shift, 0.0);

    vec2 march_result = marchRay(cam, uv_center);
    float t_hit = march_result.x;
    bool hit = march_result.y > 0.5;

    // Chromatic aberration (escalates with chaos) -- geometry once, color 3x
    float ca = 0.005 * (1.0 + u_chaos_clock * 6.0);
    vec2 ca_dir = vec2(cos(u_time * 2.1 + u_seed), sin(u_time * 1.7)) * ca;

    // Precompute CA-offset UVs (reuse band_shift instead of recomputing)
    float aspect = u_resolution.x / u_resolution.y;
    vec2 ca_clip = vec2(ca_dir.x * 2.0 * aspect, ca_dir.y * 2.0);

    vec3 col;
    if (hit) {
        // Compute expensive geometry ONCE
        Geometry geom = computeGeometry(cam, uv_center, t_hit);

        // Apply color 3x for chromatic aberration (cheap per call)
        // Skip per-channel CA when offset < 1px at 128px -- saves 2 color evaluations
        if (ca < 0.008) {
            col = applyHitColor(geom, uv_center, v_uv, t_hit);
        } else {
            col.r = applyHitColor(geom, uv_center + ca_clip, v_uv + ca_dir, t_hit).r;
            col.g = applyHitColor(geom, uv_center, v_uv, t_hit).g;
            col.b = applyHitColor(geom, uv_center - ca_clip, v_uv - ca_dir, t_hit).b;
        }
    } else {
        if (ca < 0.008) {
            col = shadeBackground(uv_center, v_uv);
        } else {
            col.r = shadeBackground(uv_center + ca_clip, v_uv + ca_dir).r;
            col.g = shadeBackground(uv_center, v_uv).g;
            col.b = shadeBackground(uv_center - ca_clip, v_uv - ca_dir).b;
        }
    }

    // Posterization (retro color banding, escalates with chaos)
    float levels = mix(16.0, 4.0, u_chaos_clock);
    col = floor(col * levels + 0.5) / levels;

    // Scanlines (CRT feel)
    float scan_intensity = 0.06 + u_chaos_clock * 0.12;
    float scanline = 1.0 - scan_intensity * step(0.5, fract(v_uv.y * u_resolution.y * 0.5));
    col *= scanline;

    // Bright glitch flash at high chaos (palette-aware, not white)
    if (u_chaos_clock > 0.7) {
        float flash = hash(vec3(floor(u_time * 60.0), 0.0, 0.0));
        if (flash < 0.03) {
            float flash_hue = fract(u_hue / 6.2832 + hash(vec3(floor(u_time * 30.0), 1.0, 0.0)));
            col = hsv2rgb(vec3(flash_hue, 0.6, 1.0));
        }
    }

    vec3 flash_col = hsv2rgb(vec3(fract(u_hue / 6.2832), 0.5, 1.0));
    col = mix(col, flash_col, u_flash);
    frag_color = vec4(col, 1.0);
}
