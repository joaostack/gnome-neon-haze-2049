-- Neon Haze 2049 · @LABEL@
local p = {
@PALETTE@
}
-- Keep the optional Neon Haze NvChad UI in sync when its hooks repaint.
local ui = package.loaded["configs.palette"]
if type(ui) == "table" and type(ui.colors) == "table" and ui.colors.amber and ui.colors.cyan then
  for key, value in pairs(p) do ui.colors[key] = value end
end
local transparent = vim.g.neon_haze_transparent
if transparent == nil then
  transparent = vim.api.nvim_get_hl(0, { name = "Normal", link = false }).bg == nil
end
local bg = transparent and "NONE" or p.bg
vim.opt.termguicolors = true
vim.cmd("highlight clear")
vim.g.colors_name = "neon-haze"

local function paint(groups, fg, background, opts)
  local spec = vim.tbl_extend("force", { fg = fg, bg = background }, opts or {})
  for name in groups:gmatch("%S+") do
    vim.api.nvim_set_hl(0, name, spec)
  end
end

paint("Normal NormalNC SignColumn EndOfBuffer", p.fg, bg)
paint("NormalFloat Pmenu TelescopeNormal", p.fg, p.surface)
paint("FloatBorder TelescopeBorder WinSeparator", p.border, p.surface)
paint("CursorLine ColorColumn", nil, p.surface)
paint("LineNr NonText Whitespace", p.muted)
paint("CursorLineNr Title TelescopeTitle NvimTreeRootFolder", p.amber, nil, { bold = true })
paint("Visual PmenuSel TelescopeSelection", p.fg, p.card)
paint("Search IncSearch MatchParen StatusLine", p.bg, p.amber, { bold = true })
paint("StatusLineNC", p.muted, p.surface)
paint("Comment @comment", p.muted, nil, { italic = true })
paint("Keyword Statement Conditional Repeat Exception @keyword", p.amber, nil, { bold = true })
paint("Function @function @function.call @function.method @constructor", p.cyan)
paint("String Character @string @character DiagnosticHint Added GitSignsAdd", p.green)
paint("Constant Number Boolean Float @number @boolean @constant", p.pink)
paint("Type Structure Special @type @module NvimTreeFolderName", p.blue)
paint("Identifier @variable", p.fg)
paint("Operator Delimiter @operator @punctuation.bracket", p.cyan)
paint("Error ErrorMsg DiagnosticError Deleted GitSignsDelete", p.red)
paint("DiagnosticWarn WarningMsg Todo", p.amber)
paint("DiagnosticInfo Changed GitSignsChange Directory TelescopeMatching", p.cyan)
paint("DiagnosticUnderlineError", nil, nil, { undercurl = true, sp = p.red })
