local wow = require("tests.lua.helpers.wow")

-- Queston Forever's public add-on API (QuestonForever.API, version 1, documented at the top of its RowSlots.lua):
-- RegisterRowDecorator(owner, spec) returns true, or false and why; Queston then calls spec.OnAttach(slot, questID)
-- when a pooled row's slot shows a quest and spec.OnDetach(slot, questID) when it no longer does.
local registered

local function queston(version)
  registered = {}
  _G.QuestonForever = { API = {
    version = version or 1,
    RegisterRowDecorator = function(_, owner, spec)
      registered[#registered + 1] = { owner = owner, spec = spec }
      return true
    end,
  } }
end

local function setup(opts)
  opts = opts or {}
  wow.reset()
  _G.QuestonForever = nil
  if not opts.late then
    queston(opts.version)
  end
  wow.loadAddon()
  wow.fire("ADDON_LOADED", "ForeverSpeech")
  wow.fire("PLAYER_LOGIN")
end

local function toggle(slot)
  return rawget(slot, "ForeverSpeechToggle")
end

after_each(function()
  _G.QuestonForever = nil
end)

describe("Queston Forever's quest tracker", function()
  it("registers the addon's row decorator once, a slot of the play button's size", function()
    setup()
    assert.equals(1, #registered)
    assert.equals("ForeverSpeech", registered[1].owner)
    assert.equals(14, registered[1].spec.width)
    assert.is_function(registered[1].spec.OnAttach)
    assert.is_function(registered[1].spec.OnDetach)
    assert.is_true(ForeverSpeech.TrackerButtons.Queston())
  end)

  it("puts a play button in each row's slot, follows the pooled rows, empties it when the row leaves", function()
    setup()
    local spec = registered[1].spec
    local slotA, slotB = wow.newRegion("Frame"), wow.newRegion("Frame")
    spec.OnAttach(slotA, 101)
    spec.OnAttach(slotB, 102)
    assert.same({ 101, 102 }, ForeverSpeech.TrackerButtons.QuestonQuests())
    local b = toggle(slotA)
    assert.equals(101, rawget(b, "questID"))
    assert.is_true(b:IsShown())
    spec.OnDetach(slotA, 101)
    assert.is_nil(rawget(b, "questID")) -- no quest: hidden (the test client's frames answer any missing field)
    spec.OnAttach(slotA, 103) -- the pooled row shows another quest: the same button
    assert.equals(b, toggle(slotA))
    assert.same({ 102, 103 }, ForeverSpeech.TrackerButtons.QuestonQuests())
  end)

  it("plays the row's quest on a click", function()
    setup()
    local played
    ForeverSpeech.Player.PlayQuest = function(questID) played = questID end
    local slot = wow.newRegion("Frame")
    registered[1].spec.OnAttach(slot, 101)
    toggle(slot):GetScript("OnClick")(toggle(slot), "LeftButton")
    assert.equals(101, played)
  end)

  it("registers once Queston has loaded after the addon", function()
    setup({ late = true })
    assert.is_false(ForeverSpeech.TrackerButtons.Queston())
    queston()
    wow.fire("ADDON_LOADED", "QuestonForever")
    assert.equals(1, #registered)
    assert.is_true(ForeverSpeech.TrackerButtons.Queston())
  end)

  it("leaves an API of another version alone", function()
    setup({ version = 0 })
    assert.equals(0, #registered)
    assert.is_false(ForeverSpeech.TrackerButtons.Queston())
  end)
end)
