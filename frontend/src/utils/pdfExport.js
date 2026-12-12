import { jsPDF } from 'jspdf'
import autoTable from 'jspdf-autotable'
import { formatCurrency, formatDateTime, formatNumber } from './formatters.js'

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
  businessName = 'VoltStock Electronics Retail',
  reportTitle = 'Inventory Stock Sheet',
  generatedAt = new Date().toISOString(),
  appliedFilters = {},
  summary = {},
  items = [],
  orientation = 'landscape', // 'landscape' | 'portrait'
  filename = 'voltstock-stock-report.pdf',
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
    formatCurrency(item.cost_price),
    formatCurrency(item.selling_price),
    formatCurrency(item.inventory_value),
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
          0: { cellWidth: 21, fontStyle: 'bold' },
          1: { cellWidth: 42 },
          2: { cellWidth: 26 },
          3: { cellWidth: 10, halign: 'center' },
          4: { cellWidth: 13, halign: 'right', fontStyle: 'bold' },
          5: { cellWidth: 18, halign: 'right' },
          6: { cellWidth: 19, halign: 'right' },
          7: { cellWidth: 20, halign: 'right', fontStyle: 'bold' },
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
  const summaryBoxHeight = 22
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
    { label: 'TOTAL ITEMS (SKUs)', value: formatNumber(summary.total_items ?? items.length) },
    { label: 'TOTAL UNITS IN STOCK', value: formatNumber(summary.total_units ?? 0) },
    { label: 'INVENTORY VALUE (COST)', value: formatCurrency(summary.total_cost_value ?? 0) },
    { label: 'RETAIL VALUATION', value: formatCurrency(summary.total_retail_value ?? 0) },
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
    doc.setFontSize(11.5)
    doc.setTextColor(idx === 2 ? 79 : 15, idx === 2 ? 70 : 23, idx === 2 ? 229 : 42)
    doc.text(metric.value, cx, finalY + 16)
  })

  // Stamp Page X of Y footer across every page
  const totalPages = doc.getNumberOfPages()
  for (let p = 1; p <= totalPages; p++) {
    doc.setPage(p)
    doc.setDrawColor(226, 232, 240)
    doc.setLineWidth(0.25)
    doc.line(marginX, pageHeight - 12, pageWidth - marginX, pageHeight - 12)

    doc.setFont('helvetica', 'normal')
    doc.setFontSize(7.8)
    doc.setTextColor(100, 116, 139)
    doc.text(`${businessName} · Confidential Stock Report`, marginX, pageHeight - 7.5)
    doc.text(`Page ${p} of ${totalPages}`, pageWidth - marginX, pageHeight - 7.5, { align: 'right' })
  }

  if (autoSave) {
    doc.save(filename)
  }
  return { totalPages, doc }
}
