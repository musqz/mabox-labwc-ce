-- Based on the Mabox conky of the same kind (mabox-i18n-files, GPL).
-- Draws the logo with cairo: conky's ${image} writes alpha 0 into an ARGB window, so a compositor
-- adds the logo to the wallpaper and it burns out on light ones.

require 'cairo'
pcall(require, 'cairo_xlib') -- newer conky: xlib is a module of its own
require 'rsvg'

local HOME = os.getenv('HOME') or ''

local function render(handle, cr, x, y, size)
    if rsvg_render_document_at then -- newer rsvg bindings
        rsvg_render_document_at(handle, cr, x, y, size, size)
        return
    end
    if rsvg_handle_render_document and RsvgRectangle then
        local r = RsvgRectangle:create()
        r.x, r.y, r.width, r.height = x, y, size, size
        rsvg_handle_render_document(handle, cr, r, nil)
        RsvgRectangle:destroy(r)
        return
    end
    -- very old bindings: scale by hand
    local dim = RsvgDimensionData:create()
    rsvg_handle_get_dimensions(handle, dim)
    cairo_translate(cr, x, y)
    cairo_scale(cr, size / dim.width, size / dim.height)
    rsvg_handle_render_cairo(handle, cr)
    RsvgDimensionData:destroy(dim)
end

function conky_musbox_logo(path, size)
    if conky_window == nil then return end
    path = path or conky_parse('${template0}')
    if path == nil or path == '' then path = '~/.local/share/musbox/logo-conky.svg' end
    path = path:gsub('^~', HOME)
    size = tonumber(size) or tonumber((conky_parse('${template1}') or ''):match('^(%d+)')) or 96

    local cs = cairo_xlib_surface_create(conky_window.display,
        conky_window.drawable, conky_window.visual,
        conky_window.width, conky_window.height)
    local cr = cairo_create(cs)

    -- read every frame: the SVG changes with the colors
    local handle = rsvg_create_handle_from_file(path)
    if handle then
        local x = math.floor((conky_window.width - size) / 2)
        local y = math.floor((conky_window.height - size) / 2)
        render(handle, cr, x, y, size)
        rsvg_destroy_handle(handle)
    end

    cairo_destroy(cr)
    cairo_surface_destroy(cs)
end
