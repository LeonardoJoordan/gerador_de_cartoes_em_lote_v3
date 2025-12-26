import sys
import json
from PySide6.QtWidgets import (QApplication, QMainWindow, QGraphicsView, QGraphicsScene, 
                               QGraphicsRectItem, QGraphicsTextItem, QGraphicsItem, QGraphicsLineItem,
                               QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QTextEdit,
                               QSpinBox, QPushButton, QFormLayout, QFrame, QInputDialog,
                               QFontComboBox, QCheckBox, QComboBox, QDoubleSpinBox)
from PySide6.QtCore import Qt, Signal, QPointF
from PySide6.QtGui import (QBrush, QPen, QColor, QFont, QPainter, 
                           QTextOption, QTextBlockFormat, QTextCursor, QTextCharFormat)


# --- CONFIGURAÇÃO DE UNIDADES ---
DPI = 96  # Resolução padrão de tela (no futuro, usaremos 300 para impressão)

def mm_to_px(mm):
    return (mm * DPI) / 25.4

def px_to_mm(px):
    return (px * 25.4) / DPI

# --- 1. A Linha Guia Editável ---
class Guideline(QGraphicsLineItem):
    def __init__(self, position_px, is_vertical=True):
        super().__init__()
        self.is_vertical = is_vertical
        
        if is_vertical:
            self.setLine(0, -10000, 0, 10000)
            self.setPos(position_px, 0)
        else:
            self.setLine(-10000, 0, 10000, 0)
            self.setPos(0, position_px)

        pen = QPen(QColor("#00bcd4"), 1, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        self.setPen(pen)

        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable | 
                      QGraphicsItem.GraphicsItemFlag.ItemIsSelectable |
                      QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setZValue(10)

    def mouseDoubleClickEvent(self, event):
        """
        Ao clicar duas vezes, abre diálogo que aceita EXPRESSÕES MATEMÁTICAS.
        Ex: '200/2', '297-15', '10*3'
        """
        rect = self.scene().sceneRect()
        
        if self.is_vertical:
            axis_name = "Horizontal (X)"
            total_px = rect.width()
            current_px = self.pos().x()
        else:
            axis_name = "Vertical (Y)"
            total_px = rect.height()
            current_px = self.pos().y()

        total_mm = px_to_mm(total_px)
        current_mm = px_to_mm(current_px)

        # Texto explicativo mostrando o total disponível
        label = (f"Posição (mm). Total disponível: {total_mm:.2f} mm\n"
                 f"Pode usar contas: '100/2', '{total_mm:.0f}-10', etc.")
        
        # Agora usamos getText para permitir digitar contas
        expression, ok = QInputDialog.getText(
            None, 
            f"Editar Guia {axis_name}", 
            label, 
            QLineEdit.EchoMode.Normal,
            f"{current_mm:.2f}"
        )

        if ok and expression:
            try:
                # 1. Troca vírgula por ponto (caso o usuário digite 10,5)
                sanitized = expression.replace(",", ".")
                
                # 2. Mágica: Avalia a expressão matemática
                # AVISO: eval é perigoso em web, mas seguro aqui no desktop local do usuário
                # Restringimos o ambiente para evitar comandos maliciosos, só permitindo matemática básica
                allowed_chars = set("0123456789.+-*/() ")
                if not set(sanitized).issubset(allowed_chars):
                    raise ValueError("Caracteres inválidos")
                
                final_val_mm = float(eval(sanitized))
                
                # 3. Aplica
                new_px = mm_to_px(final_val_mm)
                
                if self.is_vertical:
                    self.setPos(new_px, 0)
                else:
                    self.setPos(0, new_px)
                
                self.scene().update()
                
            except Exception as e:
                print(f"Erro na conta: {e}")
                # Aqui poderia ter um QMessageBox avisando do erro de sintaxe

        super().mouseDoubleClickEvent(event)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            curr_pos = value
            if self.is_vertical:
                return QPointF(curr_pos.x(), 0)
            else:
                return QPointF(0, curr_pos.y())
        return super().itemChange(change, value)


# --- 2. A Caixa Inteligente (Atualizada com Estilos) ---
# --- 2. A Caixa Inteligente (Com Alinhamento Vertical) ---
class DesignerBox(QGraphicsRectItem):
    SNAP_DISTANCE = 15

    def __init__(self, x, y, w, h, text="Placeholder"):
        super().__init__(0, 0, w, h)
        self.setPos(x, y) 
        
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable | 
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable |
            QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        
        self.setPen(QPen(Qt.GlobalColor.red, 2, Qt.PenStyle.DashLine))
        self.setBrush(QBrush(QColor(255, 255, 255, 50)))
        self.setZValue(100)

        # Estado interno
        self.vertical_align = "top" # top, center, bottom

        self.text_item = QGraphicsTextItem(text, self)
        self.text_item.setFont(QFont("Arial", 16))
        self.text_item.setDefaultTextColor(Qt.GlobalColor.black)
        
        # Monitora mudanças no texto para recalcular posição vertical automaticamente
        self.text_item.document().contentsChanged.connect(self.recalculate_text_position)

        # Configura largura inicial
        self.text_item.setTextWidth(w) 
        self.text_item.setPos(0, 0)

    # --- Lógica de Alinhamento Vertical ---
    def set_vertical_alignment(self, align_str):
        """top, center, bottom"""
        self.vertical_align = align_str
        self.recalculate_text_position()

    def recalculate_text_position(self):
        """Calcula o Y do texto baseado na altura da caixa vs altura do texto"""
        # Garante que o wrap está correto para a largura atual
        self.text_item.setTextWidth(self.rect().width())
        
        doc_h = self.text_item.document().size().height()
        box_h = self.rect().height()
        
        y = 0
        if self.vertical_align == "center":
            y = (box_h - doc_h) / 2
        elif self.vertical_align == "bottom":
            y = box_h - doc_h
            
        self.text_item.setPos(0, y)

    # --- Lógica de Alinhamento Horizontal ---
    def set_alignment(self, align_str):
        option = self.text_item.document().defaultTextOption()
        if align_str == "center": option.setAlignment(Qt.AlignmentFlag.AlignCenter)
        elif align_str == "right": option.setAlignment(Qt.AlignmentFlag.AlignRight)
        elif align_str == "justify": option.setAlignment(Qt.AlignmentFlag.AlignJustify)
        else: option.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.text_item.document().setDefaultTextOption(option)

    def set_block_format(self, indent=None, line_height=None):
        cursor = QTextCursor(self.text_item.document())
        cursor.select(QTextCursor.SelectionType.Document)
        fmt = QTextBlockFormat()
        if indent is not None: 
            fmt.setTextIndent(indent)
        if line_height is not None:
            # LineHeightTypes.ProportionalHeight = 1
            fmt.setLineHeight(line_height * 100.0, 1)
        cursor.mergeBlockFormat(fmt)
        self.text_item.document().setDefaultBlockFormat(fmt)  # Aplica também como padrão do documento

    # --- Geometria e Snapping ---
    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.scene():
            new_pos = value
            rect = self.rect()
            w, h = rect.width(), rect.height()
            
            x_candidates = [(new_pos.x(), 0), (new_pos.x() + w/2, w/2), (new_pos.x() + w, w)]
            y_candidates = [(new_pos.y(), 0), (new_pos.y() + h/2, h/2), (new_pos.y() + h, h)]
            
            best_x, best_y = new_pos.x(), new_pos.y()
            min_dist_x, min_dist_y = self.SNAP_DISTANCE, self.SNAP_DISTANCE

            for item in self.scene().items():
                if isinstance(item, Guideline):
                    if item.is_vertical:
                        for (cx, offset) in x_candidates:
                            if abs(cx - item.x()) < min_dist_x:
                                min_dist_x = abs(cx - item.x())
                                best_x = item.x() - offset
                    else:
                        for (cy, offset) in y_candidates:
                            if abs(cy - item.y()) < min_dist_y:
                                min_dist_y = abs(cy - item.y())
                                best_y = item.y() - offset
            return QPointF(best_x, best_y)
        return super().itemChange(change, value)

    def paint(self, painter, option, widget=None):
        if self.isSelected():
            self.setPen(QPen(Qt.GlobalColor.blue, 2, Qt.PenStyle.DashLine))
            self.setBrush(QBrush(QColor(0, 100, 255, 30)))
        else:
            self.setPen(QPen(Qt.GlobalColor.gray, 1, Qt.PenStyle.DotLine))
            self.setBrush(QBrush(QColor(255, 255, 255, 10)))
        super().paint(painter, option, widget)


# --- 3. Painel de Propriedades (Dimensões) ---
class CaixaDeTextoPanel(QWidget):
    widthChanged = Signal(int)
    heightChanged = Signal(int)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        
        lbl = QLabel("CAIXA DE TEXTO")
        lbl.setStyleSheet("font-weight: bold; font-size: 12px; margin-bottom: 5px;")
        layout.addWidget(lbl)
        
        form = QFormLayout()
        form.setSpacing(8)

        self.spin_w = QSpinBox()
        self.spin_w.setRange(10, 5000)
        self.spin_w.setSuffix(" px")
        self.spin_w.valueChanged.connect(self.widthChanged.emit)
        form.addRow("Largura:", self.spin_w)

        self.spin_h = QSpinBox()
        self.spin_h.setRange(10, 5000)
        self.spin_h.setSuffix(" px")
        self.spin_h.valueChanged.connect(self.heightChanged.emit)
        form.addRow("Altura:", self.spin_h)

        layout.addLayout(form)
        layout.addStretch()

    def load_from_item(self, box: DesignerBox):
        self.blockSignals(True) 
        rect = box.rect()
        self.spin_w.setValue(int(rect.width()))
        self.spin_h.setValue(int(rect.height()))
        self.blockSignals(False)


# --- 3b. Painel de Editor de Texto (Turbinado) ---
class EditorDeTextoPanel(QWidget):
    htmlChanged = Signal(str)
    fontFamilyChanged = Signal(QFont)
    fontSizeChanged = Signal(int)
    boldChanged = Signal(bool)
    alignChanged = Signal(str)
    verticalAlignChanged = Signal(str) # Novo Sinal
    indentChanged = Signal(float)
    lineHeightChanged = Signal(float)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        lbl = QLabel("EDITOR DE TEXTO")
        lbl.setStyleSheet("font-weight: bold; font-size: 12px; border-bottom: 1px solid #ccc;")
        layout.addWidget(lbl)
        
        # 1. Conteúdo
        layout.addWidget(QLabel("Texto:"))
        self.txt_content = QTextEdit()
        self.txt_content.setMinimumHeight(80)
        self.txt_content.textChanged.connect(lambda: self.htmlChanged.emit(self.txt_content.toHtml()))
        layout.addWidget(self.txt_content)
        
        # 2. Fonte e Tamanho
        row_font = QHBoxLayout()
        self.cbo_font = QFontComboBox()
        self.cbo_font.currentFontChanged.connect(self.set_font_family)
        self.spin_size = QSpinBox()
        self.spin_size.setRange(6, 300)
        self.spin_size.valueChanged.connect(self.set_font_size)
        row_font.addWidget(self.cbo_font, 2)
        row_font.addWidget(self.spin_size, 1)
        layout.addLayout(row_font)

        # 3. Negrito e Alinhamentos (Horizontal e Vertical)
        row_style = QHBoxLayout()
        
        # --- BARRA DE FERRAMENTAS ---
        self.btn_bold = QPushButton("B")
        self.btn_bold.setFixedWidth(30)
        self.btn_bold.setStyleSheet("font-weight: bold")
        self.btn_bold.setCheckable(True)
        self.btn_bold.clicked.connect(lambda: self.set_format_attribute("bold"))

        self.btn_italic = QPushButton("I")
        self.btn_italic.setFixedWidth(30)
        self.btn_italic.setStyleSheet("font-style: italic")
        self.btn_italic.setCheckable(True)
        self.btn_italic.clicked.connect(lambda: self.set_format_attribute("italic"))

        self.btn_underline = QPushButton("U")
        self.btn_underline.setFixedWidth(30)
        self.btn_underline.setStyleSheet("text-decoration: underline")
        self.btn_underline.setCheckable(True)
        self.btn_underline.clicked.connect(lambda: self.set_format_attribute("underline"))

        # Adiciona na linha
        row_style.addWidget(self.btn_bold)
        row_style.addWidget(self.btn_italic)
        row_style.addWidget(self.btn_underline)
        
        # Horizontal
        self.cbo_align = QComboBox()
        self.cbo_align.addItems(["Esq", "Cen", "Dir", "Just"])
        self.cbo_align.setToolTip("Alinhamento Horizontal")
        self._align_map = ["left", "center", "right", "justify"]
        self.cbo_align.currentIndexChanged.connect(lambda idx: self.alignChanged.emit(self._align_map[idx]))

        # Vertical (NOVO)
        self.cbo_valign = QComboBox()
        self.cbo_valign.addItems(["Topo", "Meio", "Base"])
        self.cbo_valign.setToolTip("Alinhamento Vertical")
        self._valign_map = ["top", "center", "bottom"]
        self.cbo_valign.currentIndexChanged.connect(lambda idx: self.verticalAlignChanged.emit(self._valign_map[idx]))

        row_style.addWidget(self.cbo_align)
        row_style.addWidget(self.cbo_valign)
        layout.addLayout(row_style)

        # 4. Espaçamentos
        form_space = QFormLayout()
        self.spin_indent = QDoubleSpinBox()
        self.spin_indent.setRange(0, 500)
        self.spin_indent.setSuffix(" px")
        self.spin_indent.valueChanged.connect(lambda val: self.indentChanged.emit(val))
        form_space.addRow("Recuo 1ª:", self.spin_indent)
        
        self.spin_lh = QDoubleSpinBox()
        self.spin_lh.setRange(0.5, 5.0)
        self.spin_lh.setSingleStep(0.1)
        self.spin_lh.setValue(1.15)
        self.spin_lh.valueChanged.connect(lambda val: self.lineHeightChanged.emit(val))
        form_space.addRow("Entrelinha:", self.spin_lh)
        
        layout.addLayout(form_space)
        layout.addStretch()
        self.txt_content.cursorPositionChanged.connect(self.update_buttons_state)

    def update_buttons_state(self):
        """Verifica a formatação onde o cursor está e atualiza os botões visualmente."""
        fmt = self.txt_content.currentCharFormat()
        
        # Bloqueia sinais para não disparar formatação novamente ao mudar visual do botão
        self.btn_bold.blockSignals(True)
        self.btn_italic.blockSignals(True)
        self.btn_underline.blockSignals(True)

        self.btn_bold.setChecked(fmt.fontWeight() == QFont.Weight.Bold)
        self.btn_italic.setChecked(fmt.fontItalic())
        self.btn_underline.setChecked(fmt.fontUnderline())

        self.btn_bold.blockSignals(False)
        self.btn_italic.blockSignals(False)
        self.btn_underline.blockSignals(False)

    def set_font_family(self, font):
        """Aplica a família da fonte ao texto."""
        cursor = self.txt_content.textCursor()
        if not cursor.hasSelection():
            cursor.select(QTextCursor.SelectionType.Document)
        
        fmt = QTextCharFormat()
        fmt.setFontFamily(font.family())
        cursor.mergeCharFormat(fmt)
        self.txt_content.setFocus()
        self.fontFamilyChanged.emit(font)

    def set_font_size(self, size):
        """Aplica o tamanho da fonte ao texto."""
        cursor = self.txt_content.textCursor()
        if not cursor.hasSelection():
            cursor.select(QTextCursor.SelectionType.Document)
        
        fmt = QTextCharFormat()
        fmt.setFontPointSize(size)
        cursor.mergeCharFormat(fmt)
        self.txt_content.setFocus()
        self.fontSizeChanged.emit(size)

    def set_format_attribute(self, attr_type):
        """Aplica negrito/itálico/sublinhado preservando fonte e tamanho."""
        cursor = self.txt_content.textCursor()
        if not cursor.hasSelection():
            cursor.select(QTextCursor.SelectionType.Document)

        # 1. CLONA o formato atual da seleção (preserva tamanho, fonte, cor)
        fmt = cursor.charFormat()

        # 2. Modifica apenas o atributo desejado no clone
        if attr_type == "bold":
            is_bold = fmt.fontWeight() == QFont.Weight.Bold
            new_weight = QFont.Weight.Normal if is_bold else QFont.Weight.Bold
            fmt.setFontWeight(new_weight)
        
        elif attr_type == "italic":
            fmt.setFontItalic(not fmt.fontItalic())
            
        elif attr_type == "underline":
            fmt.setFontUnderline(not fmt.fontUnderline())

        # 3. Aplica o clone modificado de volta na seleção
        cursor.setCharFormat(fmt)
        
        self.txt_content.setFocus()

    def load_from_item(self, box: DesignerBox):
        self.blockSignals(True) 
        
        self.txt_content.setHtml(box.text_item.toHtml())
        
        font = box.text_item.font()
        self.cbo_font.setCurrentFont(font)
        self.spin_size.setValue(font.pointSize())
        self.btn_bold.setChecked(font.bold())
        
        # Horizontal
        opt = box.text_item.document().defaultTextOption()
        align = opt.alignment()
        if align & Qt.AlignmentFlag.AlignRight: self.cbo_align.setCurrentIndex(2)
        elif align & Qt.AlignmentFlag.AlignCenter: self.cbo_align.setCurrentIndex(1)
        elif align & Qt.AlignmentFlag.AlignJustify: self.cbo_align.setCurrentIndex(3)
        else: self.cbo_align.setCurrentIndex(0)

        # Vertical (NOVO)
        v_idx = 0
        if box.vertical_align == "center": v_idx = 1
        elif box.vertical_align == "bottom": v_idx = 2
        self.cbo_valign.setCurrentIndex(v_idx)
        
        # Espaçamento
        cursor = QTextCursor(box.text_item.document())
        fmt = cursor.blockFormat()
        self.spin_indent.setValue(fmt.textIndent())
        
        # LineHeightTypes.ProportionalHeight = 1
        if fmt.lineHeightType() == 1:
            self.spin_lh.setValue(fmt.lineHeight() / 100.0)
        else:
            self.spin_lh.setValue(1.15)

        self.blockSignals(False)


# --- 4. Janela Principal (Final) ---
class EditorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoMakeCard V3.3 - Editor Completo (mm)")
        self.resize(1200, 800)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        # CENA
        self.scene = QGraphicsScene(0, 0, 1000, 1000) 
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setBackgroundBrush(QBrush(QColor("#e0e0e0")))
        
        self.bg_rect = self.scene.addRect(0, 0, 1000, 1000, QPen(Qt.NoPen), QBrush(Qt.GlobalColor.white))
        self.bg_rect.setZValue(-100)
        
        total_w_mm = px_to_mm(1000)
        total_h_mm = px_to_mm(1000)
        self.scene.addText(f"Área: {total_w_mm:.1f}mm x {total_h_mm:.1f}mm").setPos(10, 10)
        
        main_layout.addWidget(self.view, 1)

        # PAINEL DIREITO
        right_container = QWidget()
        right_container.setFixedWidth(300)
        right_layout = QVBoxLayout(right_container)
        
        # Guias
        grp_guides = QFrame()
        ly_guides = QVBoxLayout(grp_guides)
        ly_guides.setContentsMargins(0, 0, 0, 10)
        ly_guides.addWidget(QLabel("<b>LINHAS GUIA</b>"))
        ly_guides.addWidget(QLabel("<small>Duplo clique para editar (mm)</small>"))
        btn_guide_v = QPushButton("Add Guia Vertical (|)")
        btn_guide_v.clicked.connect(lambda: self.add_guide(vertical=True))
        btn_guide_h = QPushButton("Add Guia Horizontal (-)")
        btn_guide_h.clicked.connect(lambda: self.add_guide(vertical=False))
        ly_guides.addWidget(btn_guide_v)
        ly_guides.addWidget(btn_guide_h)
        right_layout.addWidget(grp_guides)

        # Separador
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.HLine)
        sep1.setFrameShadow(QFrame.Shadow.Sunken)
        right_layout.addWidget(sep1)

        # Caixas
        grp_boxes = QFrame()
        ly_boxes = QVBoxLayout(grp_boxes)
        ly_boxes.setContentsMargins(0, 0, 0, 10)
        ly_boxes.addWidget(QLabel("<b>CAIXA DE TEXTO</b>"))
        self.btn_add = QPushButton("+ Adicionar Caixa Texto")
        self.btn_add.setMinimumHeight(40)
        self.btn_add.clicked.connect(self.add_new_box)
        ly_boxes.addWidget(self.btn_add)
        right_layout.addWidget(grp_boxes)

        # Painel Dimensões
        self.caixa_texto = CaixaDeTextoPanel()
        self.caixa_texto.setEnabled(False)
        self.caixa_texto.widthChanged.connect(self.update_width)
        self.caixa_texto.heightChanged.connect(self.update_height)
        right_layout.addWidget(self.caixa_texto)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setFrameShadow(QFrame.Shadow.Sunken)
        right_layout.addWidget(sep2)

        # Painel Editor Texto
        self.editor_texto = EditorDeTextoPanel()
        self.editor_texto.setEnabled(False)
        self.editor_texto.htmlChanged.connect(self.update_text_html)
        self.editor_texto.fontFamilyChanged.connect(self.update_font_family)
        self.editor_texto.fontSizeChanged.connect(self.update_font_size)
        self.editor_texto.alignChanged.connect(self.update_align)
        self.editor_texto.verticalAlignChanged.connect(self.update_vertical_align) # NOVO
        self.editor_texto.indentChanged.connect(self.update_indent)
        self.editor_texto.lineHeightChanged.connect(self.update_line_height)
        right_layout.addWidget(self.editor_texto)

        # Botão Salvar
        self.btn_save = QPushButton("Salvar JSON")
        self.btn_save.setMinimumHeight(40)
        self.btn_save.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold;")
        self.btn_save.clicked.connect(self.export_to_json)

        right_layout.addStretch()
        right_layout.addWidget(self.btn_save)
        main_layout.addWidget(right_container)

        self.scene.selectionChanged.connect(self.on_selection_changed)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete:
            selected = self.scene.selectedItems()
            for item in selected: self.scene.removeItem(item)
            self.editor_texto.setEnabled(False)
            self.caixa_texto.setEnabled(False)
        else:
            super().keyPressEvent(event)

    def add_guide(self, vertical):
        self.scene.addItem(Guideline(500, is_vertical=vertical))

    def add_new_box(self):
        box = DesignerBox(350, 450, 300, 60, "{campo}")
        self.scene.addItem(box)
        self.scene.clearSelection()
        box.setSelected(True)

    def on_selection_changed(self):
        sel = self.scene.selectedItems()
        boxes = [i for i in sel if isinstance(i, DesignerBox)]
        if boxes:
            self.editor_texto.load_from_item(boxes[0])
            self.editor_texto.setEnabled(True)
            self.caixa_texto.load_from_item(boxes[0])
            self.caixa_texto.setEnabled(True)
        else:
            self.editor_texto.setEnabled(False)
            self.caixa_texto.setEnabled(False)

    def _get_selected(self) -> DesignerBox | None:
        sel = self.scene.selectedItems()
        boxes = [i for i in sel if isinstance(i, DesignerBox)]
        return boxes[0] if boxes else None

    # --- SLOTS ---
    def update_text_html(self, html_content):
        box = self._get_selected()
        if box: 
            box.text_item.setHtml(html_content)
            # Recalcula posição vertical caso o texto mude de tamanho
            box.recalculate_text_position()
    
    def update_font_family(self, font):
        box = self._get_selected()
        if box:
            f = box.text_item.font()
            f.setFamily(font.family())
            box.text_item.setFont(f)

    def update_font_size(self, size):
        box = self._get_selected()
        if box:
            f = box.text_item.font()
            f.setPointSize(size)
            box.text_item.setFont(f)

    def update_width(self, width):
        box = self._get_selected()
        if box:
            r = box.rect()
            box.setRect(0, 0, width, r.height())
            box.recalculate_text_position() # IMPORTANTE: Recalcular Y se a largura muda (wrap)

    def update_height(self, height):
        box = self._get_selected()
        if box:
            r = box.rect()
            box.setRect(0, 0, r.width(), height)
            box.recalculate_text_position() # IMPORTANTE: Recalcular Y se a altura muda

    def update_align(self, align_str):
        box = self._get_selected()
        if box: box.set_alignment(align_str)

    def update_vertical_align(self, align_str):
        box = self._get_selected()
        if box: box.set_vertical_alignment(align_str)

    def update_indent(self, val):
        box = self._get_selected()
        if box: box.set_block_format(indent=val)

    def update_line_height(self, val):
        box = self._get_selected()
        if box: box.set_block_format(line_height=val)

    def export_to_json(self):
        boxes_data = []
        for item in self.scene.items():
            if isinstance(item, DesignerBox):
                pos = item.pos()
                r = item.rect()
                font = item.text_item.font()
                
                # Align Horiz
                opt = item.text_item.document().defaultTextOption()
                h_code = opt.alignment()
                h_align = "left"
                if h_code & Qt.AlignmentFlag.AlignCenter: h_align = "center"
                elif h_code & Qt.AlignmentFlag.AlignRight: h_align = "right"
                elif h_code & Qt.AlignmentFlag.AlignJustify: h_align = "justify"

                # Formatação
                fmt = item.text_item.document().begin().blockFormat()
                lh = 1.15
                # LineHeightTypes.ProportionalHeight = 1
                if fmt.lineHeightType() == 1:
                    lh = fmt.lineHeight() / 100.0

                box_dict = {
                    "id": item.text_item.toPlainText().replace("{", "").replace("}", "").strip(),
                    "html": item.text_item.toHtml(),  # <--- NOVA FONTE DA VERDADE (Rich Text)
                    "text_clean": item.text_item.toPlainText(), # Mantemos para leitura humana fácil
                    "x": int(pos.x()),
                    "y": int(pos.y()),
                    "w": int(r.width()),
                    "h": int(r.height()),
                    # Mantemos metadados padrão como fallback
                    "font_family_default": font.family(), 
                    "font_size_default": int(font.pointSize()),
                    "align": h_align,
                    "vertical_align": item.vertical_align,
                    "indent_px": int(fmt.textIndent()),
                    "line_height": float(f"{lh:.2f}")
                }
                boxes_data.append(box_dict)
        print(json.dumps({"name": "modelo_final_v3", "boxes": boxes_data}, indent=2))

if __name__ == "__main__":
    app = QApplication.instance() or QApplication(sys.argv)
    win = EditorWindow()
    win.show()
    sys.exit(app.exec())