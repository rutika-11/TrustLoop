/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ocean: {
          50: '#F0F5FA',
          100: '#E1EBF4',
          200: '#C3D6E8',
          300: '#8FB0CE',
          400: '#5582AA',
          500: '#2E5E8A',
          600: '#1D4770',
          700: '#134074',
          800: '#0E3159',
          900: '#0B2545',
          950: '#071A30',
        },
        champagne: {
          50: '#FBF8F2',
          100: '#F7F1E5',
          200: '#EDE0C8',
          300: '#DEC69D',
          400: '#D4B483',
          500: '#B8935A',
          600: '#9A7742',
        },
        slatebg: '#F8FAFC',
        surface: '#EEF2F6',
        risk: {
          low: '#047857',
          'low-bg': '#ECFDF5',
          medium: '#B45309',
          'medium-bg': '#FFFBEB',
          high: '#B91C1C',
          'high-bg': '#FEF2F2',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(11, 37, 69, 0.04), 0 1px 3px rgba(11, 37, 69, 0.06)',
        elevated: '0 4px 14px rgba(11, 37, 69, 0.08)',
      },
    },
  },
  plugins: [],
};
