(symbol "Connector_Generic_MountingPin:Conn_01x03_MountingPin"
  (pin_names
    (offset 1.016)
    hide
  )
  (in_bom yes)
  (on_board yes)
  (property "Reference" "J"
    (at 0 5.08 0)
    (effects
      (font
        (size 1.27 1.27)
      )
    )
  )
  (property "Value" "Conn_01x03_MountingPin"
    (at 1.27 -5.08 0)
    (effects
      (font
        (size 1.27 1.27)
      )
      (justify left)
    )
  )
  (property "Footprint" ""
    (at 0 0 0)
    (effects
      (font
        (size 1.27 1.27)
      )
      hide
    )
  )
  (property "Datasheet" "~"
    (at 0 0 0)
    (effects
      (font
        (size 1.27 1.27)
      )
      hide
    )
  )
  (property "ki_keywords" "connector"
    (at 0 0 0)
    (effects
      (font
        (size 1.27 1.27)
      )
      hide
    )
  )
  (property "ki_description" "Generic connectable mounting pin connector, single row, 01x03, script generated (kicad-library-utils/schlib/autogen/connector/)"
    (at 0 0 0)
    (effects
      (font
        (size 1.27 1.27)
      )
      hide
    )
  )
  (property "ki_fp_filters" "Connector*:*_1x??-1MP*"
    (at 0 0 0)
    (effects
      (font
        (size 1.27 1.27)
      )
      hide
    )
  )
  (symbol "Conn_01x03_MountingPin_1_1"
    (rectangle
      (start -1.27 -2.413)
      (end 0 -2.667)
      (stroke
        (width 0.1524)
        (type default)
      )
      (fill
        (type none)
      )
    )
    (rectangle
      (start -1.27 0.127)
      (end 0 -0.127)
      (stroke
        (width 0.1524)
        (type default)
      )
      (fill
        (type none)
      )
    )
    (rectangle
      (start -1.27 2.667)
      (end 0 2.413)
      (stroke
        (width 0.1524)
        (type default)
      )
      (fill
        (type none)
      )
    )
    (rectangle
      (start -1.27 3.81)
      (end 1.27 -3.81)
      (stroke
        (width 0.254)
        (type default)
      )
      (fill
        (type background)
      )
    )
    (polyline
      (pts
        (xy -1.016 -4.572)
        (xy 1.016 -4.572)
      )
      (stroke
        (width 0.1524)
        (type default)
      )
      (fill
        (type none)
      )
    )
    (text "Mounting"
      (at 0 -4.191 0)
      (effects
        (font
          (size 0.381 0.381)
        )
      )
    )
    (pin passive line
      (at -5.08 2.54 0)
      (length 3.81)
      (name "Pin_1"
        (effects
          (font
            (size 1.27 1.27)
          )
        )
      )
      (number "1"
        (effects
          (font
            (size 1.27 1.27)
          )
        )
      )
    )
    (pin passive line
      (at -5.08 0 0)
      (length 3.81)
      (name "Pin_2"
        (effects
          (font
            (size 1.27 1.27)
          )
        )
      )
      (number "2"
        (effects
          (font
            (size 1.27 1.27)
          )
        )
      )
    )
    (pin passive line
      (at -5.08 -2.54 0)
      (length 3.81)
      (name "Pin_3"
        (effects
          (font
            (size 1.27 1.27)
          )
        )
      )
      (number "3"
        (effects
          (font
            (size 1.27 1.27)
          )
        )
      )
    )
    (pin passive line
      (at 0 -7.62 90)
      (length 3.048)
      (name "MountPin"
        (effects
          (font
            (size 1.27 1.27)
          )
        )
      )
      (number "MP"
        (effects
          (font
            (size 1.27 1.27)
          )
        )
      )
    )
  )
)
