import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { IntroVideo } from '../src/components/IntroVideo'
import App from '../src/App'

vi.mock('../src/components/three/Vault3DCanvas', () => ({
  Vault3DCanvas: () => <div data-testid="mock-vault-3d">Vault3D</div>,
}))

describe('VaultSense IntroVideo & Session Flow', () => {
  beforeEach(() => {
    sessionStorage.clear()
    vi.restoreAllMocks()
  })

  it('attempts unmuted autoplay without Enable Sound button, preserves audio on block, and skips immediately on click', async () => {
    const pauseSpy = vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {})
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockRejectedValueOnce(
      new DOMException('Autoplay blocked', 'NotAllowedError')
    )

    const onComplete = vi.fn()
    render(<IntroVideo onComplete={onComplete} />)

    const video = document.querySelector('video') as HTMLVideoElement
    expect(video).toBeTruthy()
    expect(video.getAttribute('src')).toBe('/assets/vaultsense-intro.mp4')
    expect(video.muted).toBe(false)
    expect(screen.queryByRole('button', { name: /Enable Sound/i })).not.toBeInTheDocument()

    // Does not silently mute when autoplay is blocked; surfaces browser restriction instead
    await waitFor(() => {
      expect(screen.getByText(/Browser autoplay policy blocked unmuted playback/i)).toBeInTheDocument()
    })
    expect(video.muted).toBe(false)

    // Clicking Skip Intro pauses video/audio and triggers completion immediately
    fireEvent.click(screen.getByRole('button', { name: /Skip Intro/i }))
    expect(pauseSpy).toHaveBeenCalled()
    expect(onComplete).toHaveBeenCalledTimes(1)
  })

  it('transitions to homepage when video ends naturally and remembers session across refreshes', async () => {
    vi.useFakeTimers()
    vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {})
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(() => Promise.resolve())

    const { unmount } = render(<App />)
    expect(screen.getByRole('region', { name: /VaultSense Intro/i })).toBeInTheDocument()
    expect(screen.queryByText(/Your Money\./i)).not.toBeInTheDocument()

    const video = document.querySelector('video') as HTMLVideoElement
    expect(video.muted).toBe(false)

    await act(async () => {
      fireEvent.ended(video)
      vi.advanceTimersByTime(400)
    })

    vi.useRealTimers()

    expect(sessionStorage.getItem('vaultsense_intro_seen')).toBe('true')
    expect(screen.getByText(/Your Money\./i)).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: /VaultSense Intro/i })).not.toBeInTheDocument()

    unmount()
    render(<App />)
    expect(screen.queryByRole('region', { name: /VaultSense Intro/i })).not.toBeInTheDocument()
    expect(screen.getByText(/Your Money\./i)).toBeInTheDocument()
  })
})
