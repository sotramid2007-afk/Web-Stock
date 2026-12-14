import { jsPDF } from 'jspdf'
import autoTable from 'jspdf-autotable'
import { currencyState } from '../stores/currency.js'
import {
  formatDateTime,
  formatKhr,
  formatNumber,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
} from './formatters.js'

function _pdfMoney(value, opts = {}) {
  return formatPrimaryCurrency(value, { ...opts, pdfSafe: true })
}

function _pdfMoneySub(value, opts = {}) {
  return formatSecondaryCurrency(value, { ...opts, pdfSafe: true })
}

function _pdfMoneyStacked(value, opts = {}) {
  const primary = _pdfMoney(value, opts)
  const secondary = _pdfMoneySub(value, opts)
  return secondary ? `${primary}\n${secondary}` : primary
}

function _pdfRateNote() {
  if (currencyState.mode === 'usd') return ''
  return `Exchange Rate: $1.00 = ${formatKhr(1, { pdfSafe: true })}`
}

const STATUS_LABEL = {
  in_stock: 'In Stock',
  low_stock: 'Low Stock',
  out_of_stock: 'Out of Stock',
}

const STATUS_RGB = {
  in_stock: [5, 150, 105],      // emerald-600
  low_stock: [217, 119, 6],     // amber-600
  out_of_stock: [225, 29, 72],  // rose-600
}

/**
 * Generates and downloads a multi-page A4 PDF stock report.
 * - Automatically splits 100+ item tables across multiple A4 pages.
 * - Repeats table column headers at the top of every new page.
 * - Displays grand totals ONLY on the final page.
 * - Stamps "Page X of Y" footer on every page.
 */
export function generateStockReportPdf({
  businessName = 'DouDi',
  reportTitle = 'Inventory Stock Sheet',
  generatedAt = new Date().toISOString(),
  appliedFilters = {},
  summary = {},
  items = [],
  orientation = 'landscape', // 'landscape' | 'portrait'
  filename = 'doudi-stock-report.pdf',
  autoSave = true,
}) {
  const doc = new jsPDF({
    orientation,
    unit: 'mm',
    format: 'a4',
    compress: true,
  })

  const pageWidth = doc.internal.pageSize.getWidth()
  const pageHeight = doc.internal.pageSize.getHeight()
  const marginX = 12

  const filterParts = []
  if (appliedFilters.category && appliedFilters.category !== 'All Categories') {
    filterParts.push(`Category: ${appliedFilters.category}`)
  }
  if (appliedFilters.supplier && appliedFilters.supplier !== 'All Suppliers') {
    filterParts.push(`Supplier: ${appliedFilters.supplier}`)
  }
  if (appliedFilters.status && appliedFilters.status !== 'All Statuses') {
    filterParts.push(`Status: ${appliedFilters.status}`)
  }
  if (appliedFilters.search && appliedFilters.search !== 'None') {
    filterParts.push(`Search: "${appliedFilters.search}"`)
  }
  if (appliedFilters.date_range && appliedFilters.date_range !== 'All Dates') {
    filterParts.push(`Date Range: ${appliedFilters.date_range}`)
  }
  const filterLine = filterParts.length > 0 ? filterParts.join('  |  ') : 'All Inventory Items (No Filters Applied)'
  const formattedGenerated = formatDateTime(generatedAt)

  // Draw full header banner on Page 1
  doc.setFillColor(15, 23, 42) // slate-900
  doc.rect(0, 0, pageWidth, 24, 'F')
  doc.setFillColor(79, 70, 229) // indigo-600 accent bar
  doc.rect(0, 24, pageWidth, 1.4, 'F')

  doc.setTextColor(255, 255, 255)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(14)
  doc.text(businessName, marginX, 11)

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(9.5)
  doc.setTextColor(203, 213, 225)
  doc.text(reportTitle, marginX, 17.5)

  doc.setFontSize(8.5)
  doc.setTextColor(226, 232, 240)
  doc.text(`Generated: ${formattedGenerated}`, pageWidth - marginX, 11, { align: 'right' })
  doc.text(
    `Total SKUs: ${formatNumber(summary.total_items ?? items.length)}   |   Total Units: ${formatNumber(summary.total_units ?? 0)}`,
    pageWidth - marginX,
    17.5,
    { align: 'right' }
  )

  // Applied filters bar below banner
  doc.setFillColor(248, 250, 252)
  doc.setDrawColor(226, 232, 240)
  doc.roundedRect(marginX, 29, pageWidth - marginX * 2, 9.5, 1.5, 1.5, 'FD')
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(7.5)
  doc.setTextColor(71, 85, 105)
  doc.text('APPLIED FILTERS:', marginX + 3, 34.8)
  doc.setFont('helvetica', 'normal')
  doc.setTextColor(15, 23, 42)
  const maxFilterWidth = pageWidth - marginX * 2 - 33
  const truncatedFilters = doc.splitTextToSize(filterLine, maxFilterWidth)[0] || filterLine
  doc.text(truncatedFilters, marginX + 31, 34.8)

  const tableRows = items.map((item) => [
    item.sku,
    item.name,
    item.category_name,
    item.unit,
    formatNumber(item.quantity),
    _pdfMoney(item.cost_price),
    _pdfMoney(item.selling_price),
    _pdfMoney(item.inventory_value),
    STATUS_LABEL[item.stock_status] || item.stock_status,
  ])

  const isLandscape = orientation === 'landscape'

  autoTable(doc, {
    startY: 42,
    margin: { top: 20, right: marginX, bottom: 18, left: marginX },
    showHead: 'everyPage',
    head: [[
      'SKU',
      'Item Name',
      'Category',
      'Unit',
      'Qty',
      'Unit Cost',
      'Selling Price',
      'Total Value',
      'Stock Status',
    ]],
    body: tableRows,
    theme: 'grid',
    styles: {
      font: 'helvetica',
      fontSize: isLandscape ? 8.2 : 7.1,
      cellPadding: isLandscape ? 2.4 : 1.8,
      textColor: [30, 41, 59],
      lineColor: [226, 232, 240],
      lineWidth: 0.2,
      valign: 'middle',
      overflow: 'linebreak',
    },
    headStyles: {
      fillColor: [30, 41, 59],
      textColor: [255, 255, 255],
      fontStyle: 'bold',
      fontSize: isLandscape ? 8 : 7,
      halign: 'left',
    },
    alternateRowStyles: {
      fillColor: [248, 250, 252],
    },
    columnStyles: isLandscape
      ? {
          0: { cellWidth: 26, fontStyle: 'bold' },
          1: { cellWidth: 68 },
          2: { cellWidth: 38 },
          3: { cellWidth: 14, halign: 'center' },
          4: { cellWidth: 18, halign: 'right', fontStyle: 'bold' },
          5: { cellWidth: 25, halign: 'right' },
          6: { cellWidth: 26, halign: 'right' },
          7: { cellWidth: 30, halign: 'right', fontStyle: 'bold' },
          8: { cellWidth: 28, halign: 'center', fontStyle: 'bold' },
        }
      : {
          0: { cellWidth: 20, fontStyle: 'bold' },
          1: { cellWidth: 36 },
          2: { cellWidth: 25 },
          3: { cellWidth: 10, halign: 'center' },
          4: { cellWidth: 13, halign: 'right', fontStyle: 'bold' },
          5: { cellWidth: 21, halign: 'right' },
          6: { cellWidth: 21, halign: 'right' },
          7: { cellWidth: 23, halign: 'right', fontStyle: 'bold' },
          8: { cellWidth: 17, halign: 'center', fontStyle: 'bold' },
        },
    didParseCell(data) {
      if (data.section === 'head' && [4, 5, 6, 7].includes(data.column.index)) {
        data.cell.styles.halign = 'right'
      }
      if (data.section === 'head' && [3, 8].includes(data.column.index)) {
        data.cell.styles.halign = 'center'
      }
      if (data.section === 'body' && data.column.index === 8) {
        const rawItem = items[data.row.index]
        if (rawItem && STATUS_RGB[rawItem.stock_status]) {
          data.cell.styles.textColor = STATUS_RGB[rawItem.stock_status]
        }
      }
    },
    didDrawPage(data) {
      // Compact running header on pages 2..N
      if (data.pageNumber > 1) {
        doc.setFont('helvetica', 'bold')
        doc.setFontSize(8.5)
        doc.setTextColor(30, 41, 59)
        doc.text(`${businessName} — ${reportTitle}`, marginX, 11)

        doc.setFont('helvetica', 'normal')
        doc.setFontSize(7.5)
        doc.setTextColor(100, 116, 139)
        doc.text(`Generated: ${formattedGenerated}`, pageWidth - marginX, 11, { align: 'right' })

        doc.setDrawColor(203, 213, 225)
        doc.setLineWidth(0.3)
        doc.line(marginX, 14, pageWidth - marginX, 14)
      }
    },
  })

  // Render Grand Totals Summary Footer ONLY on the final page
  const showDual = currencyState.mode === 'both'
  const summaryBoxHeight = showDual ? 27 : 22
  let finalY = (doc.lastAutoTable?.finalY ?? 50) + 6

  if (finalY + summaryBoxHeight > pageHeight - 16) {
    doc.addPage()
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(8.5)
    doc.setTextColor(30, 41, 59)
    doc.text(`${businessName} — ${reportTitle} (Summary)`, marginX, 11)
    doc.setDrawColor(203, 213, 225)
    doc.line(marginX, 14, pageWidth - marginX, 14)
    finalY = 20
  }

  doc.setFillColor(241, 245, 249) // slate-100
  doc.setDrawColor(148, 163, 184)
  doc.setLineWidth(0.35)
  doc.roundedRect(marginX, finalY, pageWidth - marginX * 2, summaryBoxHeight, 2, 2, 'FD')

  const boxWidth = pageWidth - marginX * 2
  const colW = boxWidth / 4
  const metrics = [
    { label: 'TOTAL ITEMS (SKUs)', value: formatNumber(summary.total_items ?? items.length), sub: '' },
    { label: 'TOTAL UNITS IN STOCK', value: formatNumber(summary.total_units ?? 0), sub: '' },
    {
      label: 'INVENTORY VALUE (COST)',
      value: _pdfMoney(summary.total_cost_value ?? 0),
      sub: _pdfMoneySub(summary.total_cost_value ?? 0),
    },
    {
      label: 'RETAIL VALUATION',
      value: _pdfMoney(summary.total_retail_value ?? 0),
      sub: _pdfMoneySub(summary.total_retail_value ?? 0),
    },
  ]

  metrics.forEach((metric, idx) => {
    const cx = marginX + idx * colW + 5
    if (idx > 0) {
      doc.setDrawColor(203, 213, 225)
      doc.line(marginX + idx * colW, finalY + 4, marginX + idx * colW, finalY + summaryBoxHeight - 4)
    }
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(7)
    doc.setTextColor(100, 116, 139)
    doc.text(metric.label, cx, finalY + 8)

    doc.setFont('helvetica', 'bold')
    doc.setFontSize(metric.value.length > 14 ? 9.8 : 11)
    doc.setTextColor(idx === 2 ? 79 : 15, idx === 2 ? 70 : 23, idx === 2 ? 229 : 42)
    doc.text(metric.value, cx, finalY + 15.5)

    if (metric.sub) {
      doc.setFont('helvetica', 'normal')
      doc.setFontSize(8)
      doc.setTextColor(71, 85, 105)
      doc.text(metric.sub, cx, finalY + 21.8)
    }
  })

  // Stamp Page X of Y footer across every page
  const rateNote = _pdfRateNote()
  const totalPages = doc.getNumberOfPages()
  for (let p = 1; p <= totalPages; p++) {
    doc.setPage(p)
    doc.setDrawColor(226, 232, 240)
    doc.setLineWidth(0.25)
    doc.line(marginX, pageHeight - 12, pageWidth - marginX, pageHeight - 12)

    doc.setFont('helvetica', 'normal')
    doc.setFontSize(7.8)
    doc.setTextColor(100, 116, 139)
    const leftFooter = rateNote
      ? `${businessName} · Confidential Stock Report  |  ${rateNote}`
      : `${businessName} · Confidential Stock Report`
    doc.text(leftFooter, marginX, pageHeight - 7.5)
    doc.text(`Page ${p} of ${totalPages}`, pageWidth - marginX, pageHeight - 7.5, { align: 'right' })
  }

  if (autoSave) {
    doc.save(filename)
  }
  return { totalPages, doc }
}

const PAYMENT_METHOD_RGB = {
  aba: [3, 105, 161],       // sky-700
  wing: [77, 124, 15],      // lime-700
  acleda: [180, 83, 9],     // amber-700
  khqr: [190, 18, 60],      // rose-700
  cash: [5, 150, 105],      // emerald-600
}

const PAYMENT_STATUS_RGB = {
  paid: [5, 150, 105],      // emerald-600
  unpaid: [225, 29, 72],    // rose-600
  partial: [217, 119, 6],   // amber-600
}

const DELIVERY_STATUS_LABEL = {
  picked_up: 'Picked Up',
  pending: 'Pending',
  shipped: 'Shipped',
  delivered: 'Delivered',
  cancelled: 'Cancelled',
}

const DELIVERY_STATUS_RGB = {
  picked_up: [13, 148, 136], // teal-600
  pending: [217, 119, 6],    // amber-600
  shipped: [2, 132, 199],    // sky-600
  delivered: [5, 150, 105],  // emerald-600
  cancelled: [225, 29, 72],  // rose-600
}

function _formatDeliveryFeeLabel(sale) {
  if (!sale.delivery_by || sale.delivery_by === 'Self Pickup') {
    return _pdfMoney(0)
  }
  if (sale.delivery_fee_paid_by === 'shop_free') {
    return Number(sale.delivery_fee || 0) > 0
      ? `Free (${_pdfMoney(sale.delivery_fee)})`
      : 'Free Delivery'
  }
  return _pdfMoney(sale.delivery_fee || 0)
}

function _methodRgb(method) {
  const key = String(method || '').trim().toLowerCase()
  return PAYMENT_METHOD_RGB[key] || [109, 40, 217] // violet-700 for Other/custom
}

function _formatDiscountLabel(sale) {
  if (!sale.has_discount || Number(sale.discount_amount || 0) <= 0) {
    return 'No'
  }
  const amt = _pdfMoney(sale.discount_amount)
  if (sale.discount_type === 'percent') {
    return `Yes: -${amt} (${sale.discount_value}%)`
  }
  return `Yes: -${amt}`
}

/**
 * Generates and downloads an A4 Portrait Sales Invoice / Payment Receipt PDF.
 */
export function generateSaleInvoicePdf(
  sale,
  { businessName = 'DouDi', autoSave = true } = {}
) {
  const doc = new jsPDF({
    orientation: 'portrait',
    unit: 'mm',
    format: 'a4',
    compress: true,
  })

  const pageWidth = doc.internal.pageSize.getWidth()
  const pageHeight = doc.internal.pageSize.getHeight()
  const marginX = 14

  // Header Banner
  doc.setFillColor(15, 23, 42)
  doc.rect(0, 0, pageWidth, 28, 'F')
  doc.setFillColor(79, 70, 229)
  doc.rect(0, 28, pageWidth, 1.5, 'F')

  doc.setTextColor(255, 255, 255)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(16)
  doc.text(businessName, marginX, 12.5)

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(9.5)
  doc.setTextColor(203, 213, 225)
  doc.text('Sales Invoice & Payment Receipt', marginX, 19.5)

  doc.setFont('helvetica', 'bold')
  doc.setFontSize(12)
  doc.setTextColor(255, 255, 255)
  doc.text(sale.invoice_no || 'INVOICE', pageWidth - marginX, 12, { align: 'right' })

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(8.5)
  doc.setTextColor(226, 232, 240)
  doc.text(`Issued: ${formatDateTime(sale.created_at)}`, pageWidth - marginX, 18.5, { align: 'right' })

  const statusText = String(sale.payment_status || 'paid').toUpperCase()
  const statusRgb = PAYMENT_STATUS_RGB[sale.payment_status] || [71, 85, 105]
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(8.5)
  doc.setTextColor(...statusRgb)
  doc.text(`STATUS: ${statusText}`, pageWidth - marginX, 24, { align: 'right' })

  // Two-column Info Cards
  const cardY = 35
  const cardH = 30
  const gap = 5
  const cardW = (pageWidth - marginX * 2 - gap) / 2

  // Bill To Card
  doc.setFillColor(248, 250, 252)
  doc.setDrawColor(226, 232, 240)
  doc.roundedRect(marginX, cardY, cardW, cardH, 2, 2, 'FD')
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(7.5)
  doc.setTextColor(100, 116, 139)
  doc.text('BILL TO / CUSTOMER', marginX + 4, cardY + 6.5)

  doc.setFont('helvetica', 'bold')
  doc.setFontSize(10.5)
  doc.setTextColor(15, 23, 42)
  doc.text(sale.customer_name || 'Walk-in Customer', marginX + 4, cardY + 13.5)

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(8.5)
  doc.setTextColor(71, 85, 105)
  doc.text(
    sale.customer_phone ? `Phone: ${sale.customer_phone}` : 'Walk-in / No phone provided',
    marginX + 4,
    cardY + 19.5
  )
  doc.text(`Recorded By: ${sale.username || 'Staff'}`, marginX + 4, cardY + 25.5)

  // Payment Info Card
  const rightCardX = marginX + cardW + gap
  doc.setFillColor(248, 250, 252)
  doc.setDrawColor(226, 232, 240)
  doc.roundedRect(rightCardX, cardY, cardW, cardH, 2, 2, 'FD')
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(7.5)
  doc.setTextColor(100, 116, 139)
  doc.text('PAYMENT DETAILS', rightCardX + 4, cardY + 6.5)

  doc.setFont('helvetica', 'bold')
  doc.setFontSize(10)
  doc.setTextColor(..._methodRgb(sale.payment_method))
  doc.text(`Method: ${sale.payment_method || 'Cash'}`, rightCardX + 4, cardY + 13.5)

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(8.5)
  doc.setTextColor(71, 85, 105)
  doc.text(
    `Paid At: ${sale.paid_at ? formatDateTime(sale.paid_at) : 'Pending Payment'}`,
    rightCardX + 4,
    cardY + 19.5
  )
  doc.text(
    `Reference: ${sale.payment_reference || '—'}`,
    rightCardX + 4,
    cardY + 25.5
  )

  // Delivery Information Strip
  const delivY = cardY + cardH + 4.5
  const hasAddress = Boolean(sale.delivery_address)
  const delivH = hasAddress ? 22 : 16
  doc.setFillColor(248, 250, 252)
  doc.setDrawColor(226, 232, 240)
  doc.roundedRect(marginX, delivY, pageWidth - marginX * 2, delivH, 2, 2, 'FD')

  doc.setFont('helvetica', 'bold')
  doc.setFontSize(7.5)
  doc.setTextColor(100, 116, 139)
  doc.text('DELIVERY TRACKING', marginX + 4, delivY + 5.5)

  const delivStatus = sale.delivery_status || 'picked_up'
  const delivRgb = DELIVERY_STATUS_RGB[delivStatus] || [71, 85, 105]
  doc.setTextColor(...delivRgb)
  doc.text(
    `STATUS: ${(DELIVERY_STATUS_LABEL[delivStatus] || delivStatus).toUpperCase()}`,
    pageWidth - marginX - 4,
    delivY + 5.5,
    { align: 'right' }
  )

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(8.3)
  doc.setTextColor(15, 23, 42)
  const courierParts = [`Delivery By: ${sale.delivery_by || 'Self Pickup'}`]
  if (sale.delivery_contact) courierParts.push(`Contact: ${sale.delivery_contact}`)
  if (sale.delivery_tracking_no) courierParts.push(`Tracking #: ${sale.delivery_tracking_no}`)
  doc.text(courierParts.join('   |   '), marginX + 4, delivY + 11.5)

  if (hasAddress) {
    doc.setFontSize(8)
    doc.setTextColor(71, 85, 105)
    const addrText = doc.splitTextToSize(
      `Address: ${sale.delivery_address}`,
      pageWidth - marginX * 2 - 8
    )[0]
    doc.text(addrText || '', marginX + 4, delivY + 17.5)
  }

  // Line Items Table
  const items = sale.items || []
  const bodyRows = items.map((si, idx) => [
    String(idx + 1),
    si.item_sku || '',
    si.item_name || 'Item',
    `${formatNumber(si.quantity)} ${si.item_unit || 'pcs'}`,
    _pdfMoney(si.unit_price),
    _pdfMoney(si.line_total),
  ])

  autoTable(doc, {
    startY: delivY + delivH + 6,
    margin: { top: 20, right: marginX, bottom: 20, left: marginX },
    showHead: 'everyPage',
    head: [['#', 'SKU', 'Product Description', 'Qty', 'Unit Price', 'Line Total']],
    body: bodyRows,
    theme: 'grid',
    styles: {
      font: 'helvetica',
      fontSize: 8.5,
      cellPadding: 2.8,
      textColor: [30, 41, 59],
      lineColor: [226, 232, 240],
      lineWidth: 0.25,
      valign: 'middle',
    },
    headStyles: {
      fillColor: [30, 41, 59],
      textColor: [255, 255, 255],
      fontStyle: 'bold',
      fontSize: 8,
    },
    alternateRowStyles: { fillColor: [248, 250, 252] },
    columnStyles: {
      0: { cellWidth: 10, halign: 'center' },
      1: { cellWidth: 26, fontStyle: 'bold' },
      2: { cellWidth: 68 },
      3: { cellWidth: 20, halign: 'right', fontStyle: 'bold' },
      4: { cellWidth: 28, halign: 'right' },
      5: { cellWidth: 30, halign: 'right', fontStyle: 'bold' },
    },
    didParseCell(data) {
      if (data.section === 'head' && [3, 4, 5].includes(data.column.index)) {
        data.cell.styles.halign = 'right'
      }
      if (data.section === 'head' && data.column.index === 0) {
        data.cell.styles.halign = 'center'
      }
    },
  })

  // Summary Totals & Note
  let summaryY = (doc.lastAutoTable?.finalY ?? 110) + 8
  const grandTotalSub = _pdfMoneySub(sale.total_amount)
  const totalsH = grandTotalSub ? 42 : 35
  if (summaryY + totalsH + 6 > pageHeight - 18) {
    doc.addPage()
    summaryY = 20
  }

  const totalsW = 80
  if (sale.note) {
    const noteW = pageWidth - marginX * 2 - (totalsW + 6)
    doc.setFillColor(248, 250, 252)
    doc.setDrawColor(226, 232, 240)
    doc.roundedRect(marginX, summaryY, noteW, totalsH, 2, 2, 'FD')
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(7.5)
    doc.setTextColor(100, 116, 139)
    doc.text('NOTE', marginX + 4, summaryY + 6)
    doc.setFont('helvetica', 'normal')
    doc.setFontSize(8.2)
    doc.setTextColor(30, 41, 59)
    const wrappedNote = doc.splitTextToSize(sale.note, noteW - 8).slice(0, 6)
    doc.text(wrappedNote, marginX + 4, summaryY + 12)
  }

  const totalsX = pageWidth - marginX - totalsW
  doc.setFillColor(241, 245, 249)
  doc.setDrawColor(148, 163, 184)
  doc.roundedRect(totalsX, summaryY, totalsW, totalsH, 2, 2, 'FD')

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(8.5)
  doc.setTextColor(71, 85, 105)
  doc.text('Subtotal:', totalsX + 4, summaryY + 7)
  doc.setTextColor(15, 23, 42)
  doc.text(_pdfMoney(sale.subtotal), totalsX + totalsW - 4, summaryY + 7, { align: 'right' })

  doc.setTextColor(71, 85, 105)
  const discLabel =
    sale.has_discount && sale.discount_type === 'percent'
      ? `Discount (${sale.discount_value}%):`
      : 'Discount:'
  doc.text(discLabel, totalsX + 4, summaryY + 13.5)
  if (sale.has_discount && Number(sale.discount_amount) > 0) {
    doc.setTextColor(180, 83, 9)
    doc.setFont('helvetica', 'bold')
    doc.text(`-${_pdfMoney(sale.discount_amount)}`, totalsX + totalsW - 4, summaryY + 13.5, {
      align: 'right',
    })
  } else {
    doc.setTextColor(100, 116, 139)
    doc.text(_pdfMoney(0), totalsX + totalsW - 4, summaryY + 13.5, { align: 'right' })
  }

  doc.setFont('helvetica', 'normal')
  doc.setTextColor(71, 85, 105)
  doc.text('Delivery Fee:', totalsX + 4, summaryY + 20)
  if (sale.delivery_by !== 'Self Pickup' && sale.delivery_fee_paid_by === 'shop_free') {
    doc.setTextColor(5, 150, 105)
    doc.setFont('helvetica', 'bold')
    doc.text('Free Delivery', totalsX + totalsW - 4, summaryY + 20, { align: 'right' })
  } else {
    doc.setTextColor(15, 23, 42)
    doc.text(_pdfMoney(sale.delivery_fee || 0), totalsX + totalsW - 4, summaryY + 20, {
      align: 'right',
    })
  }

  doc.setDrawColor(203, 213, 225)
  doc.line(totalsX + 4, summaryY + 24, totalsX + totalsW - 4, summaryY + 24)

  const grandTotalPrimary = _pdfMoney(sale.total_amount)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(grandTotalPrimary.length > 13 ? 9.5 : 10.5)
  doc.setTextColor(79, 70, 229)
  doc.text('GRAND TOTAL:', totalsX + 4, summaryY + 30.5)
  doc.text(grandTotalPrimary, totalsX + totalsW - 4, summaryY + 30.5, {
    align: 'right',
  })

  if (grandTotalSub) {
    doc.setFont('helvetica', 'normal')
    doc.setFontSize(7.2)
    doc.setTextColor(100, 116, 139)
    doc.text(`Rate: $1 = ${formatKhr(1, { pdfSafe: true })}`, totalsX + 4, summaryY + 37)
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(8.8)
    doc.setTextColor(67, 56, 202)
    doc.text(grandTotalSub, totalsX + totalsW - 4, summaryY + 37, { align: 'right' })
  }

  // Footer across pages
  const rateNote = _pdfRateNote()
  const totalPages = doc.getNumberOfPages()
  for (let p = 1; p <= totalPages; p++) {
    doc.setPage(p)
    doc.setDrawColor(226, 232, 240)
    doc.setLineWidth(0.25)
    doc.line(marginX, pageHeight - 13, pageWidth - marginX, pageHeight - 13)
    doc.setFont('helvetica', 'normal')
    doc.setFontSize(7.8)
    doc.setTextColor(100, 116, 139)
    const leftFooter = rateNote
      ? `${businessName} · Thank you for your business  |  ${rateNote}`
      : `${businessName} · Thank you for your business`
    doc.text(leftFooter, marginX, pageHeight - 8)
    doc.text(`Page ${p} of ${totalPages}`, pageWidth - marginX, pageHeight - 8, { align: 'right' })
  }

  const filename = `${sale.invoice_no || 'invoice'}.pdf`
  if (autoSave) {
    doc.save(filename)
  }
  return { totalPages, doc }
}

/**
 * Generates an A4 Landscape Sales & Payment Report PDF respecting active filters,
 * with a summary footer showing total revenue per payment method (ABA, Wing, ACLEDA, KHQR, Cash, etc.)
 * and total discounts given.
 */
export function generateSalesReportPdf({
  businessName = 'DouDi',
  reportTitle = 'Sales & Payment Tracking Report',
  generatedAt = new Date().toISOString(),
  appliedFilters = {},
  summary = {},
  sales = [],
  filename = 'doudi-sales-payment-report.pdf',
  autoSave = true,
}) {
  const doc = new jsPDF({
    orientation: 'landscape',
    unit: 'mm',
    format: 'a4',
    compress: true,
  })

  const pageWidth = doc.internal.pageSize.getWidth()
  const pageHeight = doc.internal.pageSize.getHeight()
  const marginX = 12

  const filterParts = []
  if (appliedFilters.customer && appliedFilters.customer !== 'All Customers') {
    filterParts.push(`Customer: ${appliedFilters.customer}`)
  }
  if (appliedFilters.payment_method && appliedFilters.payment_method !== 'All Methods') {
    filterParts.push(`Method: ${appliedFilters.payment_method}`)
  }
  if (appliedFilters.has_discount && appliedFilters.has_discount !== 'All') {
    filterParts.push(`Discount: ${appliedFilters.has_discount}`)
  }
  if (appliedFilters.payment_status && appliedFilters.payment_status !== 'All Statuses') {
    filterParts.push(`Status: ${appliedFilters.payment_status}`)
  }
  if (appliedFilters.delivery_by && appliedFilters.delivery_by !== 'All Delivery') {
    filterParts.push(`Delivery: ${appliedFilters.delivery_by}`)
  }
  if (appliedFilters.delivery_status && appliedFilters.delivery_status !== 'All Delivery Statuses') {
    filterParts.push(`Deliv. Status: ${appliedFilters.delivery_status}`)
  }
  if (appliedFilters.date_range && appliedFilters.date_range !== 'All Dates') {
    filterParts.push(`Date Range: ${appliedFilters.date_range}`)
  }
  if (appliedFilters.search && appliedFilters.search !== 'None') {
    filterParts.push(`Search: "${appliedFilters.search}"`)
  }
  const filterLine =
    filterParts.length > 0 ? filterParts.join('  |  ') : 'All Sales & Payments (No Filters Applied)'
  const formattedGenerated = formatDateTime(generatedAt)

  // Header Banner
  doc.setFillColor(15, 23, 42)
  doc.rect(0, 0, pageWidth, 24, 'F')
  doc.setFillColor(79, 70, 229)
  doc.rect(0, 24, pageWidth, 1.4, 'F')

  doc.setTextColor(255, 255, 255)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(14)
  doc.text(businessName, marginX, 11)

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(9.5)
  doc.setTextColor(203, 213, 225)
  doc.text(reportTitle, marginX, 17.5)

  doc.setFontSize(8.5)
  doc.setTextColor(226, 232, 240)
  doc.text(`Generated: ${formattedGenerated}`, pageWidth - marginX, 11, { align: 'right' })
  const headerPaidPrimary = _pdfMoney(summary.total_paid_revenue ?? 0)
  const headerPaidSub = _pdfMoneySub(summary.total_paid_revenue ?? 0)
  const headerPaidLabel = headerPaidSub ? `${headerPaidPrimary} (${headerPaidSub})` : headerPaidPrimary
  doc.text(
    `Total Orders: ${formatNumber(summary.total_sales_count ?? sales.length)}   |   Paid Revenue: ${headerPaidLabel}`,
    pageWidth - marginX,
    17.5,
    { align: 'right' }
  )

  // Applied Filters Strip
  doc.setFillColor(248, 250, 252)
  doc.setDrawColor(226, 232, 240)
  doc.roundedRect(marginX, 29, pageWidth - marginX * 2, 9.5, 1.5, 1.5, 'FD')
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(7.5)
  doc.setTextColor(71, 85, 105)
  doc.text('APPLIED FILTERS:', marginX + 3, 34.8)
  doc.setFont('helvetica', 'normal')
  doc.setTextColor(15, 23, 42)
  const maxFilterWidth = pageWidth - marginX * 2 - 33
  const truncatedFilters = doc.splitTextToSize(filterLine, maxFilterWidth)[0] || filterLine
  doc.text(truncatedFilters, marginX + 31, 34.8)

  const tableRows = sales.map((s) => {
    const productsStr = (s.items || [])
      .map((si) => `${si.item_name} x${si.quantity}`)
      .join(', ')
    const buyerStr = s.customer_phone
      ? `${s.customer_name}\n${s.customer_phone}`
      : s.customer_name || 'Walk-in Customer'
    const paidAtStr = s.paid_at
      ? `${formatDateTime(s.paid_at)}${s.payment_reference ? `\nRef: ${s.payment_reference}` : ''}`
      : 'Pending'
    const delivStatusLabel = DELIVERY_STATUS_LABEL[s.delivery_status] || s.delivery_status || 'Picked Up'
    const deliveryLines = [`${s.delivery_by || 'Self Pickup'} (${delivStatusLabel})`]
    if (s.delivery_tracking_no) deliveryLines.push(`#${s.delivery_tracking_no}`)
    if (s.delivery_address) deliveryLines.push(s.delivery_address)

    return [
      `${s.invoice_no}\n${formatDateTime(s.created_at)}`,
      buyerStr,
      productsStr || '—',
      _pdfMoney(s.subtotal),
      _formatDiscountLabel(s),
      _formatDeliveryFeeLabel(s),
      _pdfMoney(s.total_amount),
      `${s.payment_method}\n${String(s.payment_status || '').toUpperCase()}`,
      deliveryLines.join('\n'),
      paidAtStr,
    ]
  })

  autoTable(doc, {
    startY: 42,
    margin: { top: 20, right: marginX, bottom: 18, left: marginX },
    showHead: 'everyPage',
    head: [[
      'Invoice # & Date',
      'Customer',
      'Product(s) & Qty',
      'Subtotal',
      'Discount',
      'Deliv. Fee',
      'Total',
      'Payment',
      'Delivery & Tracking',
      'Paid At & Ref',
    ]],
    body: tableRows.length > 0 ? tableRows : [['—', 'No matching sales records', '—', _pdfMoney(0), 'No', _pdfMoney(0), _pdfMoney(0), '—', '—', '—']],
    theme: 'grid',
    styles: {
      font: 'helvetica',
      fontSize: 7.2,
      cellPadding: 1.9,
      textColor: [30, 41, 59],
      lineColor: [226, 232, 240],
      lineWidth: 0.2,
      valign: 'middle',
      overflow: 'linebreak',
    },
    headStyles: {
      fillColor: [30, 41, 59],
      textColor: [255, 255, 255],
      fontStyle: 'bold',
      fontSize: 7.2,
    },
    alternateRowStyles: { fillColor: [248, 250, 252] },
    columnStyles: {
      0: { cellWidth: 26, fontStyle: 'bold' },
      1: { cellWidth: 27 },
      2: { cellWidth: 38 },
      3: { cellWidth: 20, halign: 'right' },
      4: { cellWidth: 23, halign: 'center' },
      5: { cellWidth: 20, halign: 'right' },
      6: { cellWidth: 22, halign: 'right', fontStyle: 'bold' },
      7: { cellWidth: 24, halign: 'center', fontStyle: 'bold' },
      8: { cellWidth: 44 },
      9: { cellWidth: 29 },
    },
    didParseCell(data) {
      if (data.section === 'head' && [3, 5, 6].includes(data.column.index)) {
        data.cell.styles.halign = 'right'
      }
      if (data.section === 'head' && [4, 7].includes(data.column.index)) {
        data.cell.styles.halign = 'center'
      }
      if (data.section === 'body' && sales[data.row.index]) {
        const rawSale = sales[data.row.index]
        if (data.column.index === 4 && rawSale.has_discount) {
          data.cell.styles.textColor = [180, 83, 9]
          data.cell.styles.fontStyle = 'bold'
        }
        if (data.column.index === 5 && rawSale.delivery_by !== 'Self Pickup' && rawSale.delivery_fee_paid_by === 'shop_free') {
          data.cell.styles.textColor = [5, 150, 105]
          data.cell.styles.fontStyle = 'bold'
        }
        if (data.column.index === 7) {
          data.cell.styles.textColor = _methodRgb(rawSale.payment_method)
        }
      }
    },
    didDrawPage(data) {
      if (data.pageNumber > 1) {
        doc.setFont('helvetica', 'bold')
        doc.setFontSize(8.5)
        doc.setTextColor(30, 41, 59)
        doc.text(`${businessName} — ${reportTitle}`, marginX, 11)
        doc.setFont('helvetica', 'normal')
        doc.setFontSize(7.5)
        doc.setTextColor(100, 116, 139)
        doc.text(`Generated: ${formattedGenerated}`, pageWidth - marginX, 11, { align: 'right' })
        doc.setDrawColor(203, 213, 225)
        doc.setLineWidth(0.3)
        doc.line(marginX, 14, pageWidth - marginX, 14)
      }
    },
  })

  // Summary Footer on Final Page: Grand Totals + Revenue by Payment Method
  const showDual = currencyState.mode === 'both'
  const byMethod = summary.by_payment_method || []
  const neededHeight = showDual ? 60 : 52
  let finalY = (doc.lastAutoTable?.finalY ?? 60) + 7

  if (finalY + neededHeight > pageHeight - 15) {
    doc.addPage()
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(8.5)
    doc.setTextColor(30, 41, 59)
    doc.text(`${businessName} — ${reportTitle} (Payment Summary)`, marginX, 11)
    doc.setDrawColor(203, 213, 225)
    doc.line(marginX, 14, pageWidth - marginX, 14)
    finalY = 20
  }

  // Grand Totals Banner Box
  const boxW = pageWidth - marginX * 2
  const kpiH = showDual ? 24 : 19
  doc.setFillColor(241, 245, 249)
  doc.setDrawColor(148, 163, 184)
  doc.setLineWidth(0.35)
  doc.roundedRect(marginX, finalY, boxW, kpiH, 2, 2, 'FD')

  const kpiCols = [
    { label: 'TOTAL ORDERS', value: formatNumber(summary.total_sales_count ?? sales.length), sub: '', color: [15, 23, 42] },
    {
      label: 'PAID REVENUE',
      value: _pdfMoney(summary.total_paid_revenue ?? 0),
      sub: _pdfMoneySub(summary.total_paid_revenue ?? 0),
      color: [5, 150, 105],
    },
    {
      label: 'UNPAID / PARTIAL',
      value: _pdfMoney(summary.total_unpaid_amount ?? 0),
      sub: _pdfMoneySub(summary.total_unpaid_amount ?? 0),
      color: [225, 29, 72],
    },
    {
      label: 'TOTAL DISCOUNTS',
      value: _pdfMoney(summary.total_discounts_given ?? 0),
      sub: _pdfMoneySub(summary.total_discounts_given ?? 0),
      color: [180, 83, 9],
    },
    {
      label: 'TOTAL DELIVERY FEES',
      value: _pdfMoney(summary.total_delivery_fees ?? 0),
      sub: _pdfMoneySub(summary.total_delivery_fees ?? 0),
      color: [2, 132, 199],
    },
    {
      label: 'TOTAL BILLED SALES',
      value: _pdfMoney(summary.total_revenue ?? 0),
      sub: _pdfMoneySub(summary.total_revenue ?? 0),
      color: [79, 70, 229],
    },
  ]
  const colW = boxW / kpiCols.length
  kpiCols.forEach((m, idx) => {
    const cx = marginX + idx * colW + 3.5
    if (idx > 0) {
      doc.setDrawColor(203, 213, 225)
      doc.line(marginX + idx * colW, finalY + 3.5, marginX + idx * colW, finalY + kpiH - 3.5)
    }
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(6.5)
    doc.setTextColor(100, 116, 139)
    doc.text(m.label, cx, finalY + 6.8)
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(m.value.length > 12 ? 8.8 : 10)
    doc.setTextColor(...m.color)
    doc.text(m.value, cx, finalY + 14)
    if (m.sub) {
      doc.setFont('helvetica', 'normal')
      doc.setFontSize(7.2)
      doc.setTextColor(71, 85, 105)
      doc.text(m.sub, cx, finalY + 19.8)
    }
  })

  // Revenue by Payment Method Grid
  if (byMethod.length > 0) {
    const pmTitleY = finalY + kpiH + 6
    doc.setFont('helvetica', 'bold')
    doc.setFontSize(8)
    doc.setTextColor(30, 41, 59)
    doc.text('REVENUE BREAKDOWN BY PAYMENT METHOD (ABA, WING, ACLEDA, KHQR, CASH, OTHER)', marginX, pmTitleY)

    autoTable(doc, {
      startY: pmTitleY + 2.5,
      margin: { top: 20, right: marginX, bottom: 18, left: marginX },
      head: [['Payment Method', 'Orders', 'Paid Orders', 'Discounts Given', 'Paid Revenue', 'Total Billed']],
      body: byMethod.map((row) => [
        row.payment_method,
        formatNumber(row.sales_count),
        formatNumber(row.paid_count),
        _pdfMoney(row.discount_amount),
        _pdfMoneyStacked(row.paid_amount),
        _pdfMoneyStacked(row.total_amount),
      ]),
      theme: 'grid',
      styles: {
        font: 'helvetica',
        fontSize: 7.8,
        cellPadding: 2,
        textColor: [30, 41, 59],
        lineColor: [226, 232, 240],
        lineWidth: 0.2,
      },
      headStyles: {
        fillColor: [51, 65, 85],
        textColor: [255, 255, 255],
        fontStyle: 'bold',
        fontSize: 7.5,
      },
      columnStyles: {
        0: { cellWidth: 55, fontStyle: 'bold' },
        1: { halign: 'right' },
        2: { halign: 'right' },
        3: { halign: 'right' },
        4: { halign: 'right', fontStyle: 'bold' },
        5: { halign: 'right', fontStyle: 'bold' },
      },
      didParseCell(data) {
        if (data.section === 'head' && data.column.index >= 1) {
          data.cell.styles.halign = 'right'
        }
        if (data.section === 'body' && data.column.index === 0 && byMethod[data.row.index]) {
          data.cell.styles.textColor = _methodRgb(byMethod[data.row.index].payment_method)
        }
      },
    })
  }

  // Stamp Page X of Y footer across every page
  const rateNote = _pdfRateNote()
  const totalPages = doc.getNumberOfPages()
  for (let p = 1; p <= totalPages; p++) {
    doc.setPage(p)
    doc.setDrawColor(226, 232, 240)
    doc.setLineWidth(0.25)
    doc.line(marginX, pageHeight - 12, pageWidth - marginX, pageHeight - 12)
    doc.setFont('helvetica', 'normal')
    doc.setFontSize(7.8)
    doc.setTextColor(100, 116, 139)
    const leftFooter = rateNote
      ? `${businessName} · Sales & Payment Report  |  ${rateNote}`
      : `${businessName} · Sales & Payment Report`
    doc.text(leftFooter, marginX, pageHeight - 7.5)
    doc.text(`Page ${p} of ${totalPages}`, pageWidth - marginX, pageHeight - 7.5, { align: 'right' })
  }

  if (autoSave) {
    doc.save(filename)
  }
  return { totalPages, doc }
}
