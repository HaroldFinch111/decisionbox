import { describe, expect, it } from 'vitest'
import { badgeOf, extensionOf, previewable, sizeText, toneOf } from '../fileKinds'

describe('附件类型标', () => {
  it('按扩展名分组，大小写不敏感', () => {
    expect(toneOf('counter_top.V')).toBe('hdl')
    expect(toneOf('top.xdc')).toBe('constraint')
    expect(toneOf('runme.log')).toBe('log')
    expect(toneOf('实验指导书.pdf')).toBe('pdf')
    expect(toneOf('tb.vcd')).toBe('wave')
    expect(toneOf('demo.zip')).toBe('zip')
    expect(toneOf('Makefile')).toBe('text')
    expect(toneOf('a.exe')).toBe('other')
  })
  it('类型标短字', () => {
    expect(badgeOf('a.v')).toBe('.v')
    expect(badgeOf('a.vhdl')).toBe('.vhdl')
    expect(badgeOf('a.ipynb')).toBe('IPYN')
    expect(badgeOf('报告.docx')).toBe('DOC')
    expect(badgeOf('Makefile')).toBe('TXT')
    expect(extensionOf('dir/x.tar')).toBe('tar')
  })
  it('文件大小与可预览类型', () => {
    expect(sizeText(512)).toBe('512 B')
    expect(sizeText(2048)).toBe('2 KB')
    expect(sizeText(3.25 * 1024 * 1024)).toBe('3.3 MB')
    expect(sizeText(null)).toBe('')
    expect(previewable('a.sv')).toBe(true)
    expect(previewable('a.pdf')).toBe(false)
  })
})
