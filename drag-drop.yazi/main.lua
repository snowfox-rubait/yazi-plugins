-- drag-drop.yazi -- drag files out of / into Yazi via ripdrag.
-- Keys (keymap.toml): , d drag out (selected/hovered), , D drag in.
-- Comma is Yazi's native sort prefix; ,d and ,D are free chords in it,
-- so native sort binds (,m ,a ,s ...) are untouched.
--
-- A terminal cannot be a Wayland drag source, so ripdrag's popup window
-- is the drag handle: keybind -> popup -> drag. Drag-out receiver decides
-- copy vs move. Drag-in accepts file paths only (text/URL drops ignored).
-- Requires: ripdrag (Arch AUR: yay -S ripdrag).

local M = {}

local function trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end

local function pct_decode(s)
	return (s:gsub("%%(%x%x)", function(h) return string.char(tonumber(h, 16)) end))
end

-- Parse ripdrag --target stdout: one dropped path per line.
-- Tolerates file:// URIs; rejects other schemes and plain text.
-- Returns paths, ignored_count.
function M.parse_drop(text)
	local paths, seen, ignored = {}, {}, 0
	for line in ((text or "") .. "\n"):gmatch("(.-)\n") do
		local t = trim(line:gsub("\r$", ""))
		if t ~= "" then
			local p = nil
			if t:sub(1, 1) == "/" then
				p = t
			else
				local uri = t:match("^file://[^/]*(/.*)$") or t:match("^file:(/.*)$")
				if uri then p = pct_decode(uri) end
			end
			if p and not seen[p] then
				seen[p] = true
				paths[#paths + 1] = p
			elseif not p then
				ignored = ignored + 1
			end
		end
	end
	return paths, ignored
end

function M.basename(p) return p:match("([^/]+)/?$") or p end
function M.dirname(p) local d = p:match("^(.*)/[^/]+/?$"); if d == "" then return "/" end return d or "/" end

-- Plan copy/move into cwd. exists_fn(path)->bool injected for tests.
-- Returns todo {{src=,dst=}}, skipped {{src=,why=}}.
function M.plan(paths, cwd, exists_fn)
	local todo, skipped, claimed = {}, {}, {}
	for _, src in ipairs(paths) do
		local name = M.basename(src)
		local dst = (cwd == "/" and "" or cwd) .. "/" .. name
		if M.dirname(src) == cwd then
			skipped[#skipped + 1] = { src = src, why = "already here" }
		elseif claimed[dst] then
			skipped[#skipped + 1] = { src = src, why = "duplicate name in drop" }
		elseif exists_fn(dst) then
			skipped[#skipped + 1] = { src = src, why = "already exists (not overwritten)" }
		else
			claimed[dst] = true
			todo[#todo + 1] = { src = src, dst = dst }
		end
	end
	return todo, skipped
end

local function notify(content, level)
	ya.notify({ title = "Drag & drop", content = content, timeout = 6, level = level or "info" })
end

local get_state
if ya and ya.sync then
	get_state = ya.sync(function()
		local tab, paths = cx.active, {}
		for _, f in pairs(tab.selected) do paths[#paths + 1] = tostring(f.url) end
		if #paths == 0 and tab.current.hovered then
			paths[1] = tostring(tab.current.hovered.url)
		end
		return paths, tostring(tab.current.cwd)
	end)
end

local function have_ripdrag()
	local out = Command("sh"):arg({ "-c", "command -v ripdrag" }):output()
	return out and out.status.success and trim(out.stdout) ~= ""
end

local function missing()
	notify("ripdrag not installed. Install: yay -S ripdrag", "error")
end

local function drag_out()
	local paths = get_state()
	if #paths == 0 then notify("No file selected or hovered", "warn"); return end
	if not have_ripdrag() then missing(); return end
	table.sort(paths)
	local args = { "--and-exit", "--all" }
	for _, p in ipairs(paths) do args[#args + 1] = p end
	local child, err = Command("ripdrag"):arg(args):spawn()
	if not child then
		notify("Failed to start ripdrag: " .. tostring(err), "error")
	end
	-- Detached popup; Yazi stays usable. -x exits after first drop,
	-- -a adds a drag-all handle for multi-select.
end

local function drag_in()
	local _, cwd = get_state()
	if not have_ripdrag() then missing(); return end
	notify("Drop files on the ripdrag window...")
	-- Async context: output() waits for popup without freezing the UI
	-- the way ui.hide() does on this build.
	local out, err = Command("ripdrag"):arg({ "--target", "--and-exit" }):output()
	if err or not out then
		notify("ripdrag failed: " .. tostring(err), "error"); return
	end
	local paths, ignored = M.parse_drop(out.stdout)
	if #paths == 0 then
		notify(ignored > 0 and "Drop contained no files (text/URL ignored)" or "Nothing dropped", "warn")
		return
	end
	local action = ya.which({ cands = {
		{ on = "c", desc = "Copy " .. #paths .. " file(s) here" },
		{ on = "m", desc = "Move " .. #paths .. " file(s) here" },
	} })
	if not action then notify("Cancelled, nothing changed"); return end
	local mode = action == 1 and "copy" or "move"
	local todo, skipped = M.plan(paths, cwd, function(p)
		local o = Command("test"):arg({ "-e", p }):output()
		return o and o.status.success
	end)
	local done, failed = 0, {}
	for _, item in ipairs(todo) do
		local cmd = mode == "copy" and { "-a", "--", item.src, item.dst }
			or { "--", item.src, item.dst }
		local o = Command(mode == "copy" and "cp" or "mv"):arg(cmd):output()
		if o and o.status.success then done = done + 1
		else failed[#failed + 1] = M.basename(item.src) end
	end
	ya.emit("refresh", {})
	local msg = string.format("%s %d file(s) into %s", mode == "copy" and "Copied" or "Moved", done, cwd)
	if #skipped > 0 then
		local names = {}
		for _, s in ipairs(skipped) do names[#names + 1] = M.basename(s.src) .. " (" .. s.why .. ")" end
		msg = msg .. "\nSkipped: " .. table.concat(names, ", ")
	end
	if #failed > 0 then msg = msg .. "\nFailed: " .. table.concat(failed, ", ") end
	if ignored > 0 then msg = msg .. "\nIgnored " .. ignored .. " non-file item(s)" end
	notify(msg, (#failed > 0) and "error" or "info")
end

local function entry_inner(self, job)
	ya.emit("escape", { visual = true })
	ya.sleep(0.1)
	local mode = job and job.args and job.args[1]
	if mode == "in" then drag_in() else drag_out() end
end

local function entry(self, job)
	local ok, err = pcall(entry_inner, self, job)
	if not ok then notify("drag-drop failed: " .. tostring(err), "error") end
end

return { entry = entry, _logic = M }
