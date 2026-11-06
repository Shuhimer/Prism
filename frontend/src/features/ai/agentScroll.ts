/** Follow new events only while the reader is near the transcript's end. */
export function nearConversationEnd(element: Pick<HTMLElement, 'scrollHeight' | 'scrollTop' | 'clientHeight'>): boolean {
  return element.scrollHeight - element.scrollTop - element.clientHeight <= 48;
}
