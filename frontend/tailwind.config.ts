import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        vault: {
          bg: '#05060A',
          sidebar: '#090D18',
          surface: '#0D1422',
          elevated: '#111B2D',
          secondary: '#172238',
          panel: '#111B2D',
          border: 'rgba(148, 163, 184, 0.12)',
          blue: '#3978FF',
          purple: '#805AD5',
          lime: '#D8F34A',
          text: '#F8FAFC',
          muted: '#94A3B8',
        },
      },
      fontFamily: {
        display: ['"Space Grotesk"', 'system-ui', 'sans-serif'],
        sans: ['"Inter"', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
} satisfies Config
