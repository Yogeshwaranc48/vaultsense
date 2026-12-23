import React, { useRef, useState } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { Float, OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import { ShieldCheck } from 'lucide-react'

const VaultCoreMesh: React.FC = () => {
  const outerRing = useRef<THREE.Mesh>(null)
  const innerRing = useRef<THREE.Mesh>(null)
  const core = useRef<THREE.Mesh>(null)

  useFrame((_, delta) => {
    if (outerRing.current) {
      outerRing.current.rotation.z += delta * 0.25
      outerRing.current.rotation.x = Math.sin(Date.now() * 0.0005) * 0.25
    }
    if (innerRing.current) {
      innerRing.current.rotation.y -= delta * 0.4
      innerRing.current.rotation.x += delta * 0.15
    }
    if (core.current) {
      core.current.rotation.y += delta * 0.3
    }
  })

  return (
    <Float speed={1.8} rotationIntensity={0.3} floatIntensity={0.6}>
      <group>
        {/* Outer security ring */}
        <mesh ref={outerRing}>
          <torusGeometry args={[1.85, 0.08, 24, 96]} />
          <meshStandardMaterial color="#2F6BFF" metalness={0.85} roughness={0.2} emissive="#183A9A" emissiveIntensity={0.5} />
        </mesh>

        {/* Secondary lime telemetry ring */}
        <mesh ref={innerRing} rotation={[Math.PI / 3, 0, 0]}>
          <torusGeometry args={[1.4, 0.05, 20, 80]} />
          <meshStandardMaterial color="#D8F34A" metalness={0.75} roughness={0.25} emissive="#7F921A" emissiveIntensity={0.35} />
        </mesh>

        {/* Central vault icosahedron */}
        <mesh ref={core}>
          <icosahedronGeometry args={[0.92, 1]} />
          <meshStandardMaterial
            color="#0F172A"
            metalness={0.9}
            roughness={0.18}
            wireframe={false}
          />
        </mesh>

        {/* Subtle geometric lattice */}
        <mesh scale={1.03}>
          <icosahedronGeometry args={[0.92, 1]} />
          <meshBasicMaterial color="#2F6BFF" wireframe transparent opacity={0.35} />
        </mesh>
      </group>
    </Float>
  )
}

class WebGLErrorBoundary extends React.Component<
  { fallback: React.ReactNode; children: React.ReactNode },
  { hasError: boolean }
> {
  constructor(props: { fallback: React.ReactNode; children: React.ReactNode }) {
    super(props)
    this.state = { hasError: false }
  }
  static getDerivedStateFromError() {
    return { hasError: true }
  }
  render() {
    if (this.state.hasError) return this.props.fallback
    return this.props.children
  }
}

export const Vault3DCanvas: React.FC = () => {
  const [webglSupported] = useState(() => {
    try {
      const canvas = document.createElement('canvas')
      return !!(window.WebGLRenderingContext && (canvas.getContext('webgl') || canvas.getContext('webgl2')))
    } catch {
      return false
    }
  })

  const fallback = (
    <div className="h-full w-full flex flex-col items-center justify-center rounded-3xl border border-white/10 bg-gradient-to-br from-[#0B1020] to-[#05060A] p-8">
      <div className="h-24 w-24 rounded-full border-2 border-[#2F6BFF]/60 flex items-center justify-center bg-[#2F6BFF]/10 mb-4">
        <ShieldCheck className="h-10 w-10 text-[#D8F34A]" />
      </div>
      <p className="font-display text-sm text-[#8B92A5]">Encrypted Personal Finance Vault</p>
    </div>
  )

  if (!webglSupported) return fallback

  return (
    <WebGLErrorBoundary fallback={fallback}>
      <div className="h-full w-full min-h-[340px]">
        <Canvas camera={{ position: [0, 0, 5.2], fov: 42 }} dpr={[1, 2]}>
          <ambientLight intensity={0.6} />
          <directionalLight position={[4, 5, 4]} intensity={1.8} color="#FFFFFF" />
          <pointLight position={[-4, -3, 2]} intensity={1.5} color="#2F6BFF" />
          <pointLight position={[3, 2, -2]} intensity={1.2} color="#D8F34A" />
          <VaultCoreMesh />
          <OrbitControls enableZoom={false} enablePan={false} autoRotate autoRotateSpeed={0.6} />
        </Canvas>
      </div>
    </WebGLErrorBoundary>
  )
}
