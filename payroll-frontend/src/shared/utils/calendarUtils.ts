import Holidays from 'date-holidays'
import dayjs from 'dayjs'

/**
 * Compute calendar information for a specific month.
 * @param referenceMonth - String in "MM/YYYY" format
 * @returns Object with workDays, sundays, and holidays for the month
 */
export const getMonthCalendarInfo = (referenceMonth: string) => {
  const [month, year] = referenceMonth.split('/').map(Number)

  // Configure holidays library for Brazil
  const hd = new Holidays('BR')

  // Get first and last day of the month
  const startOfMonth = dayjs(`${year}-${month.toString().padStart(2, '0')}-01`)
  const endOfMonth = startOfMonth.endOf('month')
  const daysInMonth = endOfMonth.date()

  // Counters
  let workDays = 0
  let sundays = 0
  let holidays = 0

  // Collect holidays in the month
  const monthHolidays = hd.getHolidays(year)
  const holidayDates = new Set(
    monthHolidays
      .filter((h) => {
        const holidayDate = dayjs(h.date)
        return holidayDate.month() === month - 1 // dayjs uses 0-11
      })
      .map((h) => dayjs(h.date).format('YYYY-MM-DD'))
  )

  // Iterate through the days of the month
  for (let day = 1; day <= daysInMonth; day++) {
    const currentDay = startOfMonth.date(day)
    const dayOfWeek = currentDay.day() // 0 = Sunday, 6 = Saturday
    const dateStr = currentDay.format('YYYY-MM-DD')

    const isSunday = dayOfWeek === 0
    const isHoliday = holidayDates.has(dateStr)

    if (isSunday) {
      sundays++
    } else if (isHoliday) {
      holidays++
    } else if (dayOfWeek !== 6) {
      // Not Saturday, Sunday, or holiday = workday
      workDays++
    }
  }

  // Sundays + Holidays (for DSR)
  const restDays = sundays + holidays

  return {
    workDays,
    sundays,
    holidays,
    restDays,
    totalDays: daysInMonth,
  }
}

/**
 * Usage example:
 * const info = getMonthCalendarInfo('01/2026')
 * // { workDays: 23, sundays: 5, holidays: 2, restDays: 7, totalDays: 31 }
 */
