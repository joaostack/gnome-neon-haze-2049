# >>> Neon Haze 2049 >>>
typeset -U path
path=("$HOME/.local/bin" $path)
if (( ! $+functions[omz] )) && [[ -z ${ZSH_COMPDUMP:-} ]]; then
  export ZSH="${ZSH:-$HOME/.oh-my-zsh}"
  ZSH_THEME=""
  plugins=(git sudo zsh-autosuggestions zsh-syntax-highlighting)
  source "$ZSH/oh-my-zsh.sh"
else
  for nh_plugin in zsh-autosuggestions zsh-syntax-highlighting; do
    [[ $nh_plugin == zsh-autosuggestions ]] && (( $+functions[_zsh_autosuggest_start] )) && continue
    [[ $nh_plugin == zsh-syntax-highlighting ]] && (( $+functions[_zsh_highlight] )) && continue
    for nh_root in "${ZSH_CUSTOM:-$ZSH/custom}" "$ZSH"; do
      nh_file="$nh_root/plugins/$nh_plugin/$nh_plugin.plugin.zsh"
      if [[ -r $nh_file ]]; then
        source "$nh_file"
        break
      fi
    done
  done
  unset nh_plugin nh_root nh_file
fi
if (( $+commands[eza] )); then
  alias ls='eza --icons=auto'
  alias ll='eza -lh --git --icons=auto --group-directories-first'
  alias la='eza -lah --icons=auto --group-directories-first'
  alias lt='eza --tree --level=2 --icons=auto'
fi
if (( $+commands[starship] && ! $+functions[prompt_starship_precmd] )) && [[ $TERM != dumb ]]; then
  eval "$(starship init zsh)"
fi
# <<< Neon Haze 2049 <<<
