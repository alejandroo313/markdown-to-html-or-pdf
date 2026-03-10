---@diagnostic disable: undefined-global
function CodeBlock(block)
  if block.classes:includes("mermaid") then
    return pandoc.RawBlock("html",
      '<div class="mermaid">\n' .. block.text .. '\n</div>')
  end
end