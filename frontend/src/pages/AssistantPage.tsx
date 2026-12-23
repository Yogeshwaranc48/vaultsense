import React, { useEffect, useRef, useState } from 'react'
import { Bot, Send, ShieldCheck, Sparkles, User as UserIcon } from 'lucide-react'
import { motion } from 'framer-motion'
import { assistantApi } from '../api/endpoints'
import { extractApiError } from '../utils/format'
import { Badge, Button, GlassCard, PageHeader, PageTransition } from '../components/ui/DesignSystem'

interface ChatMsg {
  role: 'user' | 'assistant'
  text: string
  intent?: string
}

const SUGGESTIONS = [
  'How much did I spend this month?',
  'Which category has the highest expenses?',
  'How much did I save?',
  'Show my top five transactions',
  'Am I exceeding my budget?',
  'What expenses increased?',
  'Give me three ways to improve my savings',
]

export const AssistantPage: React.FC = () => {
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: 'assistant',
      text: 'Hello! I am the VaultSense Financial Assistant. Ask me about your spending, savings, budgets, or month-over-month comparisons. All answers are computed deterministically from your verified VaultSense records.',
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const scrollEndRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const sendMessage = async (text: string) => {
    const q = text.trim()
    if (!q || loading) return
    const historyPayload = messages.slice(-10)
    setInput('')
    setMessages((prev) => [...prev, { role: 'user', text: q }])
    setLoading(true)
    try {
      const res = await assistantApi.chat(q, historyPayload)
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: res.data.answer, intent: res.data.intent },
      ])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Error: ${extractApiError(err)}` },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <PageTransition className="space-y-6 max-w-4xl mx-auto">
      <PageHeader
        eyebrow="VaultSense AI Intelligence"
        title="AI Financial Assistant"
        subtitle="Verified database aggregations · Zero fabricated figures · Raw account details isolated."
        actions={
          <Badge tone="purple">
            <ShieldCheck className="h-3.5 w-3.5 mr-1" /> Deterministic Guardrails
          </Badge>
        }
      />

      {/* Quick Prompt Cards */}
      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            onClick={() => sendMessage(s)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs bg-[#0D1422]/90 hover:bg-[#3978FF]/15 border border-white/[0.08] hover:border-[#3978FF]/40 text-[#94A3B8] hover:text-[#F8FAFC] transition-all"
          >
            <Sparkles className="h-3 w-3 text-[#7BA4FF]" />
            {s}
          </button>
        ))}
      </div>

      {/* Chat Workspace */}
      <GlassCard elevated className="relative overflow-hidden p-0">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-20 -right-16 h-56 w-56 rounded-full bg-[#805AD5]/15 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 -left-16 h-56 w-56 rounded-full bg-[#3978FF]/15 blur-3xl"
        />

        <div className="relative min-h-[420px] max-h-[540px] overflow-y-auto p-5 sm:p-6 space-y-4">
          {messages.map((m, idx) => (
            <motion.div
              key={idx}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2 }}
              className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {m.role === 'assistant' && (
                <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-[#3978FF]/25 to-[#805AD5]/25 border border-[#3978FF]/40 flex items-center justify-center shrink-0 mt-0.5">
                  <Bot className="h-4 w-4 text-[#7BA4FF]" />
                </div>
              )}
              <div
                className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-line ${
                  m.role === 'user'
                    ? 'bg-gradient-to-br from-[#3978FF] to-[#2563EB] text-white shadow-[0_6px_20px_rgba(57,120,255,0.25)]'
                    : 'bg-[#172238]/75 border border-white/[0.08] text-[#F8FAFC]'
                }`}
              >
                {m.text}
                {m.intent && (
                  <div className="mt-2 pt-2 border-t border-white/[0.07] flex items-center justify-between text-[10px] text-[#94A3B8] uppercase tracking-[0.12em]">
                    <span>Verified Intent: {m.intent}</span>
                  </div>
                )}
              </div>
              {m.role === 'user' && (
                <div className="h-8 w-8 rounded-xl bg-[#D8F34A]/15 border border-[#D8F34A]/35 flex items-center justify-center shrink-0 mt-0.5">
                  <UserIcon className="h-4 w-4 text-[#D8F34A]" />
                </div>
              )}
            </motion.div>
          ))}

          {loading && (
            <div className="flex gap-3 justify-start">
              <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-[#3978FF]/25 to-[#805AD5]/25 border border-[#3978FF]/40 flex items-center justify-center shrink-0">
                <Bot className="h-4 w-4 text-[#7BA4FF]" />
              </div>
              <div className="rounded-2xl px-4 py-3 bg-[#172238]/75 border border-white/[0.08] flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-[#7BA4FF] animate-bounce" />
                <span className="h-1.5 w-1.5 rounded-full bg-[#B794F4] animate-bounce [animation-delay:0.15s]" />
                <span className="h-1.5 w-1.5 rounded-full bg-[#D8F34A] animate-bounce [animation-delay:0.3s]" />
              </div>
            </div>
          )}
          <div ref={scrollEndRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            sendMessage(input)
          }}
          className="relative p-4 bg-[#090D18]/85 border-t border-white/[0.07] flex gap-3"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your spending, top transactions, category comparisons, or budgets..."
            className="vs-input flex-1 px-4 py-3 text-sm"
          />
          <Button type="submit" variant="lime" loading={loading} size="lg">
            <Send className="h-4 w-4" /> Ask
          </Button>
        </form>
      </GlassCard>
    </PageTransition>
  )
}
