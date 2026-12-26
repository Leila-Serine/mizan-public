"use client";

import { Canvas, useFrame } from "@react-three/fiber";
import { Component, useEffect, useMemo, useRef, type ReactNode } from "react";
import * as THREE from "three";

// A twisted, fluted toroidal sculpture with unequal lobes and jade ridges.
function JadeShell({ playing, mini = false }: { playing: boolean; mini?: boolean }) {
  const mesh = useRef<THREE.Mesh>(null);
  const clock = useRef(0);
  const geometry = useMemo(() => {
    const U = mini ? 96 : 192, V = mini ? 128 : 256;
    const positions: number[] = [], colors: number[] = [], indices: number[] = [];
    const deep = new THREE.Color("#1d5e4c");
    const jade = new THREE.Color("#7acfa2");
    const edge = new THREE.Color("#def7c5");
    const c = new THREE.Color();
    for (let i = 0; i <= U; i++) {
      const u = 2 * Math.PI * i / U;
      for (let j = 0; j <= V; j++) {
        const v = 2 * Math.PI * j / V;
        const twist = v + 0.36 * Math.sin(u) + 0.18 * Math.sin(2 * u);
        const rib = Math.pow(0.5 + 0.5 * Math.cos(20 * v + 2 * u + 0.95 * Math.sin(u)), 3.2);
        const major = 0.76 + 0.13 * Math.sin(u + 0.6) + 0.08 * Math.cos(2 * u);
        const tube = 0.64 + 0.16 * Math.cos(u - 1.0) + 0.06 * Math.sin(3 * u);
        const radius = major + (tube + 0.048 * rib) * Math.cos(twist);
        const z = 0.88 * (tube + 0.048 * rib) * Math.sin(twist) + 0.28 * Math.sin(u + 0.8) + 0.13 * Math.sin(2 * u);
        const x = radius * Math.cos(u) + 0.10 * Math.sin(v + 2 * u);
        const y = 1.07 * radius * Math.sin(u) + 0.13 * Math.cos(v - u);
        positions.push(x, y, z);
        const light = 0.26 + 0.35 * (0.5 + 0.5 * Math.cos(twist - 0.7));
        c.copy(deep).lerp(jade, light).lerp(edge, rib * 0.64);
        colors.push(c.r, c.g, c.b);
      }
    }
    for (let i = 0; i < U; i++) {
      for (let j = 0; j < V; j++) {
        const a = i * (V + 1) + j, b = a + V + 1;
        indices.push(a, b, a + 1, b, b + 1, a + 1);
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    g.setIndex(indices);
    g.computeVertexNormals();
    g.computeBoundingSphere();
    return g;
  }, [mini]);

  useEffect(() => () => geometry.dispose(), [geometry]);

  useFrame((_, delta) => {
    if (!mesh.current) return;
    if (playing) clock.current += Math.min(delta, 0.05);
    const t = clock.current;
    mesh.current.rotation.set(0.66 + 0.14 * Math.sin(t * 0.39), -0.62 + 0.24 * Math.sin(t * 0.32), -0.30 + t * 0.12);
    mesh.current.position.y = 0.055 * Math.sin(t * 0.8);
    const breath = 1 + 0.025 * Math.sin(t * 0.85);
    mesh.current.scale.set(breath, 1 / Math.sqrt(breath), breath);
  });

  return (
    <mesh ref={mesh} geometry={geometry} rotation={[0.66, -0.62, -0.30]}>
      <meshPhysicalMaterial vertexColors roughness={0.29} metalness={0.09} clearcoat={0.68} clearcoatRoughness={0.24} side={THREE.DoubleSide} />
    </mesh>
  );
}

// Tiny soft points, each with its own phase, size and brightness.
// One GPU draw call; no individual React components or external textures.
const starVertex = `
  uniform float uTime;
  uniform float uDpr;
  attribute float aPhase;
  attribute float aSize;
  attribute float aSpeed;
  varying float vTwinkle;
  varying float vTint;
  void main() {
    float pulse = 0.5 + 0.5 * sin(uTime * aSpeed + aPhase);
    vTwinkle = 0.18 + 0.82 * pow(pulse, 2.2);
    vTint = 0.5 + 0.5 * sin(aPhase * 1.7);
    vec3 pos = position;
    pos.x += 0.035 * sin(uTime * 0.31 + aPhase);
    pos.y += 0.045 * cos(uTime * 0.27 + aPhase * 1.3);
    vec4 mv = modelViewMatrix * vec4(pos, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = aSize * uDpr * (6.0 / max(2.0, -mv.z))
      * (0.82 + 0.25 * vTwinkle);
  }
`;

const starFragment = `
  varying float vTwinkle;
  varying float vTint;
  void main() {
    vec2 p = gl_PointCoord - vec2(0.5);
    float d = length(p);
    float halo = exp(-d * d * 21.0) * 0.22;
    float core = 1.0 - smoothstep(0.055, 0.25, d);
    float edge = 1.0 - smoothstep(0.34, 0.5, d);
    float alpha = (halo + core * 0.86) * edge * vTwinkle;
    vec3 mint = vec3(0.56, 0.96, 0.74);
    vec3 citron = vec3(0.91, 1.0, 0.75);
    gl_FragColor = vec4(mix(mint, citron, vTint), alpha);
  }
`;

function Particles({ playing }: { playing: boolean }) {
  const ref = useRef<THREE.Points>(null);
  const time = useRef(0);
  const { positions, phases, sizes, speeds } = useMemo(() => {
    let seed = 47;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    };
    const positions: number[] = [];
    const phases: number[] = [];
    const sizes: number[] = [];
    const speeds: number[] = [];
    for (let i = 0; i < 108; i++) {
      const angle = rand() * Math.PI * 2;
      const radius = 1.38 + Math.pow(rand(), 0.85) * 1.03;
      positions.push(
        Math.cos(angle) * radius,
        Math.sin(angle) * radius * 0.74,
        (rand() - 0.5) * 2.0
      );
      phases.push(rand() * Math.PI * 2);
      // Mostly pinpoints, with just a few brighter stars.
      sizes.push(i % 9 === 0 ? 4.5 + rand() * 2.3 : 2.1 + rand() * 2.4);
      speeds.push(0.85 + rand() * 1.9);
    }
    return {
      positions: new Float32Array(positions),
      phases: new Float32Array(phases),
      sizes: new Float32Array(sizes),
      speeds: new Float32Array(speeds)
    };
  }, []);

  const uniforms = useMemo(() => ({
    uTime: { value: 0 },
    uDpr: { value: 1 }
  }), []);

  useFrame((state, dt) => {
    if (playing) time.current += Math.min(dt, 0.05);
    uniforms.uTime.value = time.current;
    uniforms.uDpr.value = state.gl.getPixelRatio();
    if (ref.current) ref.current.rotation.y = Math.sin(time.current * 0.12) * 0.19;
  });

  return (
    <points ref={ref} frustumCulled={false}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
        <bufferAttribute attach="attributes-aPhase" args={[phases, 1]} />
        <bufferAttribute attach="attributes-aSize" args={[sizes, 1]} />
        <bufferAttribute attach="attributes-aSpeed" args={[speeds, 1]} />
      </bufferGeometry>
      <shaderMaterial
        uniforms={uniforms}
        vertexShader={starVertex}
        fragmentShader={starFragment}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
        toneMapped={false}
      />
    </points>
  );
}

// If WebGL is unavailable, keep the existing glow rather than show a different sculpture.
class SceneBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

// Capture a single still from the actual miniature; older replies can reuse it
// without allocating another WebGL context. Rendering is identical to the live scene.
function Snapshot({ onSnapshot }: { onSnapshot?: (image: string) => void }) {
  const captured = useRef(false);
  useFrame((state) => {
    state.gl.render(state.scene, state.camera);
    if (!captured.current && onSnapshot && state.gl.domElement.width > 2 && state.gl.domElement.height > 2) {
      try {
        const png = state.gl.domElement.toDataURL("image/png");
        if (png.startsWith("data:image/png;base64,")) {
          captured.current = true;
          // Avoid a React state update during the render callback.
          queueMicrotask(() => onSnapshot(png));
        }
      } catch { captured.current = true; }
    }
  }, 1);
  return null;
}

export default function OrganicScene({ playing, variant = "hero", onSnapshot }: {
  playing: boolean;
  variant?: "hero" | "mini";
  onSnapshot?: (image: string) => void;
}) {
  const mini = variant === "mini";
  return (
    <div className={`sculpture ${mini ? "sculpture-mini" : ""}`} aria-hidden="true">
      <div className="sculpture-glow" />
      <SceneBoundary>
        <Canvas
          // Ignore parent layout transforms when measuring the WebGL drawing area.
          resize={{ offsetSize: true }}
          dpr={mini ? [1, 2] : [1, 1.6]}
          frameloop={playing ? "always" : "demand"}
          camera={{ position: [0, 0, 6], fov: mini ? 34 : 39 }}
          gl={{ alpha: true, antialias: true, powerPreference: "low-power" }}
          fallback={null}
        >
          <ambientLight intensity={0.54} />
          <hemisphereLight args={["#b7ecd1", "#092b29", 0.82]} />
          <directionalLight position={[-3, 4, 4]} color="#e7ffce" intensity={3.2} />
          <directionalLight position={[3, 1, -2]} color="#69cda0" intensity={2.0} />
          <directionalLight position={[0.6, 3, -4]} color="#d5f5b7" intensity={1.15} />
          <pointLight position={[-3, -2, 3]} color="#50a98a" intensity={6} />
          <JadeShell playing={playing} mini={mini} />
          {!mini && <Particles playing={playing} />}
          {mini && <Snapshot onSnapshot={onSnapshot} />}
        </Canvas>
      </SceneBoundary>
    </div>
  );
}
