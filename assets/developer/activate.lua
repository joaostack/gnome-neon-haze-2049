-- Neon Haze 2049 · load after the user's startup theme.
vim.api.nvim_create_autocmd("VimEnter", {
  once = true,
  callback = function()
    vim.cmd("colorscheme neon-haze")
  end,
})
