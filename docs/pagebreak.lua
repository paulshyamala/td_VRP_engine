-- Exhibit layout for docs/memo.pdf (LaTeX output only).
-- Sizes each exhibit by file name and keeps the image and its caption line
-- together in one figure. A figure stays where it is if it fits, otherwise
-- it moves to the top of the next page ([!htb]); a \FloatBarrier before the
-- "6. Limitations" heading makes Exhibit 2 come out before that section.

local sizes = {
  ["fig1_fee_waterfall.png"] = {height = "35%"},
  ["fig5_replay_irr.png"] = {width = "100%", height = "55%"},
}

-- The size table for a paragraph that is just one exhibit image, or nil.
local function exhibit_size(block)
  if block.t ~= "Para" or #block.content ~= 1 or block.content[1].t ~= "Image" then
    return nil
  end
  local src = block.content[1].src
  for name, size in pairs(sizes) do
    if src:sub(-#name) == name then
      return size
    end
  end
  return nil
end

function Pandoc(doc)
  if not FORMAT:match("latex") then
    return doc
  end
  local out = {}
  local i = 1
  while i <= #doc.blocks do
    local block = doc.blocks[i]
    local size = exhibit_size(block)
    if block.t == "Header" and pandoc.utils.stringify(block.content) == "6. Limitations" then
      table.insert(out, pandoc.RawBlock("latex", "\\FloatBarrier"))
      table.insert(out, block)
    elseif size then
      local image = block.content[1]
      for key, value in pairs(size) do
        image.attributes[key] = value
      end
      table.insert(out, pandoc.RawBlock("latex", "\\begin{figure}[!htb]\\centering"))
      table.insert(out, block)
      -- The caption is the next paragraph (the italic "Exhibit N." line).
      local caption = doc.blocks[i + 1]
      if caption and caption.t == "Para" then
        table.insert(out, caption)
        i = i + 1
      end
      table.insert(out, pandoc.RawBlock("latex", "\\end{figure}"))
    else
      table.insert(out, block)
    end
    i = i + 1
  end
  doc.blocks = out
  return doc
end
