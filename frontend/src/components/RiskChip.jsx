import { RISKS } from '../utils.js'

export default function RiskChip({ level }) {
  return (
    <span className={`chip risk-${level}`} style={{ background: RISKS[level].color }}>
      {RISKS[level].label}
    </span>
  )
}
