export { getTheme } from './theme'

// Tokens expostos para casos em que um componente precisa de um valor cru
// (ex.: keyframes). Preferir SEMPRE os papéis do tema (`theme.palette.*`).
export * as tokens from './tokens'
