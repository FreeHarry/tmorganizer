<?xml version="1.0" encoding="utf-8"?>
<!-- *********************************************************************** -->
<!-- XSL template for TMOrganizer -->
<!-- Usage: Styling for Student manager printout -->
<!-- Author: Harald Hanöfner -->
<!-- *********************************************************************** -->

<xsl:stylesheet version="2.0"
    xmlns:tmo="http://4hy.de/tmorganizer/printing"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:fo="http://www.w3.org/1999/XSL/Format">

  <xsl:output method="xml" indent="yes"/>

  <!-- ********************************************************************* -->
  <!-- STYLE DEFINITIONS FOR STU-SPECIFIC TEMPLATES ************************ -->
  <!-- ********************************************************************* -->

  <!-- Body styles -->
  <xsl:attribute-set name="body">
    <xsl:attribute name="color">black</xsl:attribute>
    <xsl:attribute name="font-style">normal</xsl:attribute>
    <xsl:attribute name="font-variant">normal</xsl:attribute>
    <xsl:attribute name="font-weight">normal</xsl:attribute>
    <xsl:attribute name="font-size">11pt</xsl:attribute>
    <xsl:attribute name="line-height">normal</xsl:attribute>
    <xsl:attribute name="font-family">Calibri</xsl:attribute>
  </xsl:attribute-set>

  <!-- Header styles -->
  <xsl:attribute-set name="h1" use-attribute-sets="body">
    <xsl:attribute name="font-weight">bold</xsl:attribute>
    <xsl:attribute name="font-size">18pt</xsl:attribute>
    <xsl:attribute name="font-family">Cambria</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="h2" use-attribute-sets="body">
    <xsl:attribute name="font-weight">bold</xsl:attribute>
    <xsl:attribute name="font-size">11pt</xsl:attribute>
    <xsl:attribute name="text-transform">uppercase</xsl:attribute>
  </xsl:attribute-set>

  <!-- Table styles -->
  <xsl:attribute-set name="table">
    <xsl:attribute name="table-layout">fixed</xsl:attribute>
    <xsl:attribute name="width">100%</xsl:attribute>
    <xsl:attribute name="border-collapse">collapse</xsl:attribute>
  </xsl:attribute-set>

  <!-- Table data styles -->
  <xsl:attribute-set name="td">
    <xsl:attribute name="padding">1.5pt</xsl:attribute>
    <xsl:attribute name="padding-left">2pt</xsl:attribute>
    <xsl:attribute name="padding-right">2pt</xsl:attribute>
    <xsl:attribute name="display-align">center</xsl:attribute>
    <xsl:attribute name="border">0.0pt solid black</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="td2" use-attribute-sets="td">
    <xsl:attribute name="border">0.5pt solid black</xsl:attribute>
  </xsl:attribute-set>

  <xsl:attribute-set name="td3" use-attribute-sets="td">
    <xsl:attribute name="border">0.5pt solid black</xsl:attribute>
    <xsl:attribute name="border-bottom">1pt solid black</xsl:attribute>
  </xsl:attribute-set>

</xsl:stylesheet>
