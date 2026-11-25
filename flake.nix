{
  description = "Cable-driven parallel robot: simulation, CAD and TM4C123 firmware";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs =
    { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };

      # Simulation and CAD: uv-managed Python, plus the shared libraries the
      # PyPI wheels expect to find at runtime (cadquery/OCP, VTK, Qt).
      simPkgs = with pkgs; [
        uv
        python311
      ];

      libPath = pkgs.lib.makeLibraryPath (
        with pkgs;
        [
          stdenv.cc.cc.lib
          zlib
          glib
          expat # OCP needs libexpat.so.1: without it `import cadquery` fails
          libGL
          libxkbcommon
          fontconfig.lib
          freetype
          dbus
          wayland
          # Full X11 / XCB suite for Qt and VTK
          libX11
          libXext
          libXrender
          libXcursor # fixes the VTK Xcursor warning
          libXi # mouse input
          libXrandr # window resizing
          libxcb
          xcbutil
          xcbutilcursor # fixes the Qt 6.5 xcb cursor error
          xcbutilwm
          xcbutilimage
          xcbutilkeysyms
          xcbutilrenderutil
        ]
      );

      simHook = ''
        export LD_LIBRARY_PATH=${libPath}:$LD_LIBRARY_PATH

        # Ignore global NixOS Qt theming for these PyPI-based apps
        unset QT_STYLE_OVERRIDE
        unset QT_QPA_PLATFORMTHEME

        # Force Qt onto X11 (Xwayland): VTK cannot handle Wayland windows natively
        export QT_QPA_PLATFORM=xcb
      '';

      # Firmware for the EK-TM4C123GXL. Bare metal: TivaWare needs a TI login,
      # which would make the build non-reproducible.
      fwPkgs = with pkgs; [
        gcc-arm-embedded # arm-none-eabi-gcc / objcopy / gdb
        lm4flash # flashes over the on-board ICDI
        openocd # fallback flasher + debugging
        gnumake
        just # task runner: see ./justfile
        picocom # serial console for `just monitor`
      ];
    in
    {
      devShells.${system} = {

        # Everything. This is what .envrc loads, so `cd` into the repo and both
        # the simulation and the firmware tools are on PATH.
        default = pkgs.mkShell {
          packages = simPkgs ++ fwPkgs;
          shellHook = simHook + ''
            echo "CDPR shell.  uv run python ...   simulation and CAD"
            echo "             just               firmware tasks (just doctor)"
          '';
        };

        # Focused subsets, if you want one without the other.
        sim = pkgs.mkShell {
          packages = simPkgs;
          shellHook = simHook;
        };

        firmware = pkgs.mkShell {
          packages = fwPkgs;
          shellHook = ''
            echo "firmware shell.  just          -> list commands"
            echo "                 just doctor   -> check toolchain + board"
            echo "                 just flash blink"
          '';
        };
      };
    };
}
