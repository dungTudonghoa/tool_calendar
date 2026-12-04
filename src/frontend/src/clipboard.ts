/** The user initiates copying; the assistant does not silently edit Calendar. */
export async function copyCalendarText(text: string): Promise<void> {
  if (!navigator.clipboard?.writeText)
    throw new Error('Không thể tự sao chép. Vui lòng chọn văn bản để copy thủ công.')
  await navigator.clipboard.writeText(text)
}
