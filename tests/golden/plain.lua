-------------------------------------------------------------------------------
-- BLAME: Alan Chapman <acchapm1@asu.edu>
-- BUILD_DATE: 2026-12-01
-- BUILD_PATH: /packages/apps/build/py-foo/1.2
-- GENERATED_BY: createmodule 2.0.0
-------------------------------------------------------------------------------

local app_path     = "/packages/apps/py-foo/1.2"
local _name        = "py-foo"
local _version     = "1.2"
local _description = [===[

  Foo does things. More detail here.

  For more information, visit:
  https://example.org
]===]

help(string.format([===[

  Name: %s
  Version: %s
  ## Description ##
  %s
]===], _name, _version, _description))

whatis("Name: " .. _name)
whatis("Version: " .. _version)
whatis("Description: Foo does things.")
whatis("URL: https://example.org")

-- Paths
prepend_path("PATH", pathJoin(app_path, "bin"))
prepend_path("LD_LIBRARY_PATH", pathJoin(app_path, "lib"))
prepend_path("CPATH", pathJoin(app_path, "include"))
