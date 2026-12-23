import React, { useEffect, useRef, useState } from 'react'

interface IntroVideoProps {
  onComplete: () => void
}

export const IntroVideo: React.FC<IntroVideoProps> = ({ onComplete }) => {
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const fadeTimerRef = useRef<number | null>(null)
  const [fadingOut, setFadingOut] = useState(false)
  const [autoplayBlocked, setAutoplayBlocked] = useState(false)

  const cleanupVideo = () => {
    const video = videoRef.current
    if (!video) return
    video.pause()
    video.currentTime = 0
  }

  useEffect(() => {
    const video = videoRef.current
    if (!video) return

    let active = true

    const attemptAudibleAutoplay = async () => {
      try {
        video.muted = false
        video.volume = 1
        await video.play()
        if (active) setAutoplayBlocked(false)
      } catch {
        // Do not silently fall back to muted playback; surface browser autoplay restriction
        if (active) setAutoplayBlocked(true)
      }
    }

    attemptAudibleAutoplay()

    return () => {
      active = false
      if (fadeTimerRef.current !== null) {
        window.clearTimeout(fadeTimerRef.current)
      }
      cleanupVideo()
    }
  }, [])

  const handleEnded = () => {
    setFadingOut(true)
    fadeTimerRef.current = window.setTimeout(() => {
      cleanupVideo()
      onComplete()
    }, 350)
  }

  const handleSkip = () => {
    if (fadeTimerRef.current !== null) {
      window.clearTimeout(fadeTimerRef.current)
    }
    cleanupVideo()
    onComplete()
  }

  const handleContainerInteraction = async () => {
    if (!autoplayBlocked) return
    const video = videoRef.current
    if (!video) return
    try {
      video.muted = false
      video.volume = 1
      await video.play()
      setAutoplayBlocked(false)
    } catch {
      // Keep restriction notice if browser still prevents playback
    }
  }

  return (
    <div
      role="region"
      aria-label="VaultSense Intro"
      onClick={handleContainerInteraction}
      className={`fixed inset-0 z-50 w-screen h-screen bg-black flex items-center justify-center overflow-hidden transition-opacity duration-300 ${
        fadingOut ? 'opacity-0' : 'opacity-100'
      }`}
    >
      <video
        ref={videoRef}
        src="/assets/vaultsense-intro.mp4"
        autoPlay
        muted={false}
        playsInline
        preload="auto"
        onEnded={handleEnded}
        onError={handleSkip}
        className="w-full h-full max-w-full max-h-full object-contain bg-black"
      />

      {autoplayBlocked && (
        <p className="fixed bottom-6 left-1/2 -translate-x-1/2 z-10 px-4 py-2 rounded-full bg-black/75 border border-white/15 text-xs text-white/80 text-center">
          Browser autoplay policy blocked unmuted playback. Click anywhere to play with sound, or Skip Intro.
        </p>
      )}

      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation()
          handleSkip()
        }}
        className="fixed top-5 right-5 z-10 px-4 py-2 rounded-full bg-white/10 hover:bg-white/20 backdrop-blur-md border border-white/20 text-xs font-medium tracking-wide text-white/90 hover:text-white transition-colors"
      >
        Skip Intro
      </button>
    </div>
  )
}
