-- ForeverSpeech: play/stop button on each quest of the objective tracker (CLAUDE.md 9.3).
-- S4: ObjectiveTrackerFrame > QuestObjectiveTracker > .ContentsFrame > recycled blocks, title in
-- block.HeaderButton. Blocks are recycled, so the button lives on the block and its quest ID is
-- re-read on every AddBlock. Unverified on Forever: block.id holding the quest ID (Retail); the
-- ID passed to GetBlock just before AddBlock is used as fallback.
local H = ForeverSpeech

local Tracker = {}
H.TrackerButtons = Tracker

local SIZE = 14
local TRACKERS = { "QuestObjectiveTracker", "CampaignQuestObjectiveTracker" }

local lastRequestedID

local function decorate(block)
  local blockID = rawget(block, "id")
  local questID = tonumber(blockID) or lastRequestedID
  H.Trace("tracker: AddBlock block.id=%s lastGetBlock=%s -> quest=%s header=%s", blockID, lastRequestedID, questID,
    rawget(block, "HeaderButton") ~= nil)
  lastRequestedID = nil
  local b = rawget(block, "ForeverSpeechToggle")
  if not b then
    b = H.PlayerFrame.MakeToggleButton(block, SIZE)
    b:SetPoint("TOPRIGHT", rawget(block, "HeaderButton") or block, "TOPRIGHT", 0, 0)
    b:SetFrameLevel((block:GetFrameLevel() or 0) + 5)
    block.ForeverSpeechToggle = b
  end
  if questID then
    b:SetQuest(questID)
  else
    b:Hide()
  end
  block.ForeverSpeechQuest = questID
end
Tracker.Decorate = decorate

local function installOn(tracker)
  hooksecurefunc(tracker, "GetBlock", function(_, id)
    lastRequestedID = tonumber(id)
  end)
  hooksecurefunc(tracker, "AddBlock", function(_, block)
    if block then
      decorate(block)
    end
  end)
  -- a click on a quest's title (2026-10-21): the window shows it (Retail's OnBlockHeaderClick; unverified on Forever,
  -- the quest log's details hook catches the click anyway when it opens the quest)
  if type(tracker.OnBlockHeaderClick) == "function" then
    hooksecurefunc(tracker, "OnBlockHeaderClick", function(_, block)
      local questID = block and (rawget(block, "ForeverSpeechQuest") or tonumber(rawget(block, "id")))
      if questID then
        H.PlayerFrame.ShowClicked(questID, "tracker")
      end
    end)
  end
end

for _, name in ipairs(TRACKERS) do
  H.WhenAvailable(function()
    local t = _G[name]
    return type(t) == "table" and type(t.AddBlock) == "function" and type(t.GetBlock) == "function"
  end, function()
    installOn(_G[name])
    H.Trace("tracker: installed on %s", name)
  end)
end

-- FlareUI (2026-11-05; MIT, its code read for the names of its frames, nothing copied): its quest tracker
-- replaces the game's (parked out of sight) with its own window, FlareUI_ObjectiveTracker, redrawn by
-- FlareUI.ObjectiveTracker:Render. After each redraw the addon decorates it as it does the game's: a play/stop
-- button on each quest's title, a click on a quest shows it in the window. Its lines are pooled buttons in the scroll
-- frame's child, each holding the quest's ID (questID; a zone heading: zone; a recipe: recipeID) and its offset (ftY);
-- a quest's lines follow each other, its title first. The followed quest (the window's logbook) is its first quest
-- shown. Its names are indexed in _G: a third-party addon, not the client's, never listed by the game check.
-- Unverified on Forever: all of it (T63).
local flare = { lines = setmetatable({}, { __mode = "k" }), first = nil, summary = nil }

local function flareTracker()
  local addon = _G["FlareUI"]
  local tracker = type(addon) == "table" and addon.ObjectiveTracker
  return type(tracker) == "table" and tracker or nil
end

-- True while FlareUI's tracker runs (its module on: it started).
function Tracker.FlareUI()
  local tracker = flareTracker()
  return tracker ~= nil and rawget(tracker, "initialized") == true
end

-- The shown lines of FlareUI's tracker, top to bottom, and the frame holding them.
local function flareLines()
  local holder = _G["FlareUI_ObjectiveTracker"]
  local content
  if type(holder) == "table" and type(holder.GetChildren) == "function" then
    for _, child in ipairs({ holder:GetChildren() }) do
      content = type(child.GetScrollChild) == "function" and child:GetScrollChild() or nil
      if content then
        break
      end
    end
  end
  local entries = {}
  if content and type(content.GetChildren) == "function" then
    for i, line in ipairs({ content:GetChildren() }) do
      if line:IsShown() then
        entries[#entries + 1] = { line = line, y = tonumber(rawget(line, "ftY")), i = i }
      end
    end
  end
  table.sort(entries, function(a, b)
    if a.y and b.y and a.y ~= b.y then
      return a.y > b.y -- offsets go down from 0
    end
    return a.i < b.i
  end)
  local lines = {}
  for i, entry in ipairs(entries) do
    lines[i] = entry.line
  end
  return lines, content
end

-- The quests shown, in order: { questID, first = its title line, last = its last line }.
local function flareGroups(lines)
  local groups, current = {}, nil
  for _, line in ipairs(lines) do
    local questID = tonumber(rawget(line, "questID"))
    if questID and current and current.questID == questID then
      current.last = line
    elseif questID then
      current = { questID = questID, first = line, last = line }
      groups[#groups + 1] = current
    else
      current = nil
    end
  end
  return groups
end

-- A click on a quest's line (left, without Shift or Ctrl: FlareUI opens it in the quest log) shows it in the window.
local function hookClick(line)
  if flare.lines[line] then
    return
  end
  flare.lines[line] = true
  line:HookScript("OnClick", function(self, button)
    local questID = tonumber(rawget(self, "questID"))
    if questID and button == "LeftButton" and not (IsShiftKeyDown() or IsControlKeyDown()) then
      H.PlayerFrame.ShowClicked(questID, "tracker")
    end
  end)
end

local function flareDecorate()
  local lines = flareLines()
  local groups = flareGroups(lines)
  local titles = {}
  for _, g in ipairs(groups) do
    titles[g.first] = g.questID
  end
  for _, line in ipairs(lines) do
    hookClick(line)
    local b = rawget(line, "ForeverSpeechToggle")
    if titles[line] and not b then
      b = H.PlayerFrame.MakeToggleButton(line, SIZE)
      -- mostly in the frame's right margin, 3 pixels in from its edge (2026-11-05, after a look in game)
      b:SetPoint("TOPRIGHT", line, "TOPRIGHT", SIZE - 5, 0)
      b:SetFrameLevel((line:GetFrameLevel() or 0) + 5)
      line.ForeverSpeechToggle = b
    end
    if b then
      b:SetQuest(titles[line]) -- nil for a line that is no longer a title: hidden
    end
  end
  -- the pooled lines no longer shown keep their button hidden
  for line in pairs(flare.lines) do
    local b = rawget(line, "ForeverSpeechToggle")
    if b and not line:IsShown() then
      b:SetQuest(nil)
    end
  end
  local first = groups[1] and groups[1].questID or nil
  local summary = string.format("%d quest(s), first=%s", #groups, tostring(first))
  if summary ~= flare.summary then -- once per change: FlareUI redraws often
    flare.summary = summary
    H.Trace("tracker: FlareUI %s", summary)
  end
  if first ~= flare.first then
    flare.first = first
    if H.PlayerFrame.TrackingChanged then
      H.PlayerFrame.TrackingChanged()
    end
  end
end

-- After FlareUI's redraw; an error here never reaches FlareUI's own code.
local function afterFlareRender()
  local ok, err = pcall(flareDecorate)
  if not ok then
    H.Trace("tracker: FlareUI decoration failed: %s", tostring(err))
  end
  if H.PlayerFrame and H.PlayerFrame.Redock then -- the window docked to it, as tall (2026-11-05)
    local docked, why = pcall(H.PlayerFrame.Redock)
    if not docked then
      H.Trace("frame: docking failed: %s", tostring(why))
    end
  end
end

-- FlareUI's tracker frame while it runs (the addon's window docks to it, ui/player_frame.lua), else nil.
function Tracker.FlareHolder()
  local holder = Tracker.FlareUI() and _G["FlareUI_ObjectiveTracker"]
  return type(holder) == "table" and holder or nil
end

-- True when FlareUI's tracker stands on the right half of the screen (its own reading, its Side method; true when it
-- cannot say).
function Tracker.FlareOnRight()
  local tracker = flareTracker()
  local ok, right = pcall(function()
    return tracker:Side()
  end)
  return not ok or right ~= false
end

-- The first quest FlareUI's tracker shows (nil without it, or minimized): the followed quest of the logbook.
function Tracker.FirstShown()
  return Tracker.FlareUI() and flare.first or nil
end

H.WhenAvailable(function()
  local tracker = flareTracker()
  return tracker ~= nil and type(tracker.Render) == "function"
end, function()
  hooksecurefunc(flareTracker(), "Render", afterFlareRender)
  H.Trace("tracker: installed on FlareUI")
end)

-- Queston Forever (2026-12-09, asked by the player: its tracker replaces the game's). Its public add-on API
-- (QuestonForever.API, version 1, documented at the top of its RowSlots.lua; its code is all rights reserved, only
-- that documentation and its names are used): a registered decorator gets a small frame, its slot, on every quest row
-- of its tracker, with room kept so the title never runs under it; Queston places, sizes and hides the slot. The play /
-- stop button sits in the slot: OnAttach gives the row's quest, OnDetach takes it back (rows are pooled). The slot is
-- not secure and the button is not either (a protected frame there would turn the decorator off). Its names are
-- indexed in _G: a third-party addon, never listed by the game check. Unverified on Forever: T73.
local QUESTON_OWNER = "ForeverSpeech"
local queston = { slots = setmetatable({}, { __mode = "k" }), registered = false }

local function questonAPI()
  local addon = _G["QuestonForever"]
  local api = type(addon) == "table" and rawget(addon, "API")
  return type(api) == "table" and (tonumber(rawget(api, "version")) or 0) >= 1
    and type(api.RegisterRowDecorator) == "function" and api or nil
end

-- The slot's button, made on its first quest.
local function questonButton(slot)
  local b = rawget(slot, "ForeverSpeechToggle")
  if not b then
    b = H.PlayerFrame.MakeToggleButton(slot, SIZE)
    b:SetPoint("CENTER", slot, "CENTER", 0, 0)
    slot.ForeverSpeechToggle = b
  end
  queston.slots[slot] = true
  return b
end

local QUESTON_SPEC = {
  width = SIZE, height = SIZE,
  OnAttach = function(slot, questID)
    questonButton(slot):SetQuest(tonumber(questID))
  end,
  OnDetach = function(slot)
    local b = rawget(slot, "ForeverSpeechToggle")
    if b then
      b:SetQuest(nil)
    end
  end,
}

-- True once the play buttons are on Queston's rows.
function Tracker.Queston()
  return queston.registered
end

-- The quests Queston's rows show with a play button (tests and debugging).
function Tracker.QuestonQuests()
  local quests = {}
  for slot in pairs(queston.slots) do
    local b = rawget(slot, "ForeverSpeechToggle")
    if b and b.questID then
      quests[#quests + 1] = b.questID
    end
  end
  table.sort(quests)
  return quests
end

H.WhenAvailable(function()
  return questonAPI() ~= nil
end, function()
  local api = questonAPI()
  local ok, result, why = pcall(api.RegisterRowDecorator, api, QUESTON_OWNER, QUESTON_SPEC) -- true, or false and why
  queston.registered = ok and result == true
  H.Trace("tracker: Queston decorator registered=%s %s", queston.registered, tostring(ok and why or result))
end)
