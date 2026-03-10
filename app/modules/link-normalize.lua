---@diagnostic disable: undefined-global

function Link(el)
  local target = el.target or ""

  if target:match("^www%.") then
    el.target = "https://" .. target
    return el
  end

  return nil
end
