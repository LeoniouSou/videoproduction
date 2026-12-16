"""Inline Daylight artwork. Only static SVG is inserted here."""
def icon(k,sz=20):
 glyphs={
 'english':'<path d="M3 5h11M8 3v2m-3 4c1 2 3.7 5 6 6M12 5C11 10 7.5 14 3 16m9 5 4.6-12h.7L22 21m-8.7-4h7.2"/>',
 'doc':'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6Zm0 .5V8h5.5M8 15l2.8 2.8L16 12.5"/>',
 'cap':'<path d="m2 9 10-5 10 5-10 5-10-5Zm4 2v5.5c3 2.8 9 2.8 12 0V11m4-2v7"/>',
 'globe':'<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4" ry="9.5"/><path d="M3 12h18"/>',
 'award':'<circle cx="12" cy="8.5" r="6"/><path d="m9 14-1.4 7.5 4.4-2.8 4.4 2.8L15 14"/>',
 'msg':'<path d="M3 4h18v13H9l-6 4V4Z"/>',
 'pin':'<path d="M20 10c0 5.5-8 12-8 12S4 15.5 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.6"/>'}
 return f'<svg viewBox="0 0 24 24" width="{sz}" height="{sz}" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">{glyphs[k]}</svg>'
def disc(k,sz=20):return f'<div class="disc">{icon(k,sz)}</div>'
def mark(txt):
 return f'<em>{txt}<svg viewBox="0 0 175 12" preserveAspectRatio="none"><path fill="#ffc53d" d="M1 7 Q52 0 113 4 Q150 6 172 1.5 Q176 1 174 6 Q159 13 103 9 Q47 6 2 11Q-1 10 1 7Z"/></svg></em>'
