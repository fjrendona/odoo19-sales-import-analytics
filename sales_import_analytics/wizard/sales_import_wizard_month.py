from odoo import api, fields, models
from odoo.tools import format_date


class SalesImportWizardMonth(models.TransientModel):
    """Impacto de la comparación en el total vendido (ventas confirmadas) de un mes.

    El total actual es el del tablero: todas las ventas vigentes del mes, de
    cualquier lote. Hay un total por decisión: el de la nueva versión (o la
    corrección parcial), que se recalcula en el formulario al marcar «Eliminar»
    en una venta que falta en el archivo, y el de reemplazar el lote, que quita
    todas las faltantes.
    """

    _name = "sales.import.wizard.month"
    _description = "Impacto de una comparación en el total de un mes"
    _order = "month"

    wizard_id = fields.Many2one(
        "sales.import.wizard", string="Asistente", required=True, ondelete="cascade", index=True
    )
    month = fields.Date(string="Primer día del mes", readonly=True)
    month_label = fields.Char(string="Mes", compute="_compute_month_label")
    currency_id = fields.Many2one(related="wizard_id.candidate_batch_id.company_id.currency_id")
    current_total = fields.Monetary(string="Total actual", readonly=True)
    planned_total = fields.Monetary(
        string="Total sin eliminar faltantes",
        readonly=True,
        help="Total del mes con las ventas actualizadas y nuevas, conservando las que faltan en el archivo.",
    )
    new_total = fields.Monetary(
        string="Total con los cambios",
        compute="_compute_new_total",
        help="Con «Guardar como nueva versión» (o al aplicar una corrección parcial).",
    )
    difference = fields.Monetary(string="Diferencia", compute="_compute_new_total")
    replace_total = fields.Monetary(
        string="Total al reemplazar",
        readonly=True,
        help="Con «Reemplazar lote»: el archivo sustituye al lote y las faltantes desaparecen.",
    )
    replace_difference = fields.Monetary(string="Diferencia al reemplazar", compute="_compute_new_total")

    @api.depends("month")
    def _compute_month_label(self):
        for line in self:
            line.month_label = line.month and format_date(self.env, line.month, date_format="MMMM y")

    @api.depends("current_total", "planned_total", "replace_total", "wizard_id.line_ids.confirm_removal")
    def _compute_new_total(self):
        for line in self:
            removed = sum(
                line.wizard_id.line_ids.filtered(
                    lambda change: change.confirm_removal and change.removal_month == line.month
                ).mapped("removal_amount")
            )
            line.new_total = line.planned_total - removed
            line.difference = line.new_total - line.current_total
            line.replace_difference = line.replace_total - line.current_total
