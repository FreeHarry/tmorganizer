<?xml version="1.0" encoding="utf-8"?>
<!-- *********************************************************************** -->
<!-- XSL template for TMOrganizer -->
<!-- Usage: Universal Meeting printouts -->
<!-- Author: Hanöfner Harald -->
<!-- *********************************************************************** -->

<xsl:stylesheet version="1.0"
    xmlns:tmo="http://4hy.de/tmorganizer/printing"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:fo="http://www.w3.org/1999/XSL/Format"
    xmlns:str="http://exslt.org/strings"
    xmlns:dates="http://exslt.org/dates-and-times"
    xmlns:xalan="http://xml.apache.org/xalan"
    xmlns:javastr="xalan:java/java.lang.String">

  <xsl:output method="xml" indent="yes"/>

  <!-- get language from given parameter and load messages file -->
  <!-- Using example: "$messages/Name/tmsg[@lang=$lang]" -->
  <xsl:param name="lang" />
  <xsl:variable name="messages" select="document('messages.xml')/messages"/>

  <!--body styles-->
  <xsl:attribute-set name="body">
    <xsl:attribute name="color">black</xsl:attribute>
    <xsl:attribute name="font-style">normal</xsl:attribute>
    <xsl:attribute name="font-variant">normal</xsl:attribute>
    <xsl:attribute name="font-weight">normal</xsl:attribute>
    <xsl:attribute name="font-size">11pt</xsl:attribute>
    <xsl:attribute name="line-height">normal</xsl:attribute>
    <xsl:attribute name="font-family">Calibri</xsl:attribute>
  </xsl:attribute-set>

  <!--header styles-->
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

  <!--table styles-->
  <xsl:attribute-set name="table">
    <xsl:attribute name="table-layout">fixed</xsl:attribute>
    <xsl:attribute name="width">100%</xsl:attribute>
    <xsl:attribute name="border-collapse">collapse</xsl:attribute>
  </xsl:attribute-set>

  <!--table data styles-->
  <xsl:attribute-set name="td">
    <xsl:attribute name="padding">1pt</xsl:attribute>
    <xsl:attribute name="padding-left">2pt</xsl:attribute>
    <xsl:attribute name="padding-right">2pt</xsl:attribute>
    <xsl:attribute name="display-align">center</xsl:attribute>
    <xsl:attribute name="border">0.0pt solid black</xsl:attribute>
  </xsl:attribute-set>

  <xsl:template match="/">
    <fo:root>

      <!-- defines the layout master -->
      <fo:layout-master-set>
        <fo:simple-page-master master-name="MasterPage"
              page-height="29.7cm" page-width="21.0cm" margin="0.8cm">
          <fo:region-body margin-top="1.5cm" margin-bottom="0.8cm"/>
          <fo:region-before extent="1.5cm"/>
          <fo:region-after extent="0.8cm" display-align="after"/>
        </fo:simple-page-master>
      </fo:layout-master-set>

      <!-- starts actual layout -->
      <fo:page-sequence master-reference="MasterPage">

        <!-- page header -->
        <fo:static-content flow-name="xsl-region-before">
          <fo:block border-bottom="2.0pt solid #575A5D" padding-bottom="1pt">
            <fo:table xsl:use-attribute-sets="table" border-bottom="0.7pt solid #575A5D">
              <fo:table-column column-width="34%"/>
              <fo:table-column column-width="66%"/>
              <fo:table-body>
                <fo:table-row>

                  <fo:table-cell xsl:use-attribute-sets="td" padding-bottom="0pt" display-align="after">
                    <fo:block xsl:use-attribute-sets="h2">
                      <fo:inline><xsl:value-of select="/tmo:tmodata/tmo:project/tmo:p_congregation"/></fo:inline>
                    </fo:block>
                  </fo:table-cell>

                  <fo:table-cell xsl:use-attribute-sets="td" padding-bottom="0pt" display-align="after">
                    <fo:block xsl:use-attribute-sets="h1" text-align="right">
                      <xsl:value-of select="$messages/ProgramCaptionUNI/tmsg[@lang=$lang]"/>
                    </fo:block>
                  </fo:table-cell>

                </fo:table-row>
              </fo:table-body>
            </fo:table>
          </fo:block>
        </fo:static-content>

        <!-- page footer -->
        <fo:static-content flow-name="xsl-region-after">
          <fo:block xsl:use-attribute-sets="body" color="#575A5D" font-weight="bold" border-top="2.0pt solid #575A5D" padding-top="1pt">
            <fo:table xsl:use-attribute-sets="table" border-top="0.7pt solid #575A5D">
              <fo:table-column column-width="66%"/>
              <fo:table-column column-width="34%"/>
              <fo:table-body>
                <fo:table-row>

                  <fo:table-cell xsl:use-attribute-sets="td">
                    <fo:block>
                      <fo:inline><xsl:value-of select="str:split(/tmo:tmodata/tmo:project/tmo:p_cdt_iso, 'T')[1]"/></fo:inline>
                      <xsl:if test="/tmo:tmodata/tmo:project/tmo:p_cuser!=''">
                        <fo:inline>,&#160;<xsl:value-of select="/tmo:tmodata/tmo:project/tmo:p_cuser"/>
                        </fo:inline>
                      </xsl:if>
                    </fo:block>
                  </fo:table-cell>

                  <fo:table-cell xsl:use-attribute-sets="td" border-left="2.0pt solid #575A5D">
                    <fo:block text-align="center">
                      <fo:inline>TMOrganizer</fo:inline>
                    </fo:block>
                  </fo:table-cell>

                </fo:table-row>
              </fo:table-body>
            </fo:table>
          </fo:block>
        </fo:static-content>

        <!-- page body -->
        <fo:flow flow-name="xsl-region-body">

          <!-- iterate through all subnodes -->
          <fo:block-container xsl:use-attribute-sets="body" page-break-inside="auto" space-after.minimum="0.6cm">

            <fo:table table-layout="fixed" width="100%">
                <fo:table-column column-width="5%"/>
                <fo:table-column column-width="70%"/>
                <fo:table-column column-width="25%"/>
              <fo:table-body>
                <xsl:apply-templates/>
              </fo:table-body>
            </fo:table>
          </fo:block-container>

          <fo:block id="SV_RefID_PageTotal"/>
        </fo:flow>
      </fo:page-sequence>
    </fo:root>
  </xsl:template>

  <!-- ************************ -->
  <!-- form each node table row -->
  <xsl:template match="tmo:node">

    <!-- an empty row as empty space distance -->
    <xsl:if test="@typ='MNode' and number(position())!=2">
      <fo:table-row>
        <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="3" padding="5pt">
          <fo:block></fo:block>
        </fo:table-cell>
      </fo:table-row>
    </xsl:if>

    <!-- time, title, names -->
    <fo:table-row>

      <!-- add specific cells for MNode -->
      <xsl:if test="@typ='MNode'">
        <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="2" display-align="before">
          <fo:block>
            <fo:list-block provisional-distance-between-starts="9pt" end-indent="9pt">
              <xsl:attribute name="start-indent">0pt</xsl:attribute>
              <fo:list-item>
                <fo:list-item-label>
                  <fo:block>
                    <fo:inline font-family="FreeMono">&#x25A0;</fo:inline>
                  </fo:block>
                </fo:list-item-label>
                <fo:list-item-body start-indent="body-start()">
                  <fo:block xsl:use-attribute-sets="h2">
                    <fo:inline xsl:use-attribute-sets="h2">
                      <xsl:value-of select="tmo:n_title_trimmed"/>
                    </fo:inline>
                    <xsl:if test="tmo:n_title!=''">
                      <fo:inline xsl:use-attribute-sets="h2">
                        (<xsl:value-of select="tmo:n_title"/>)
                      </fo:inline>
                    </xsl:if>
                    <xsl:if test="tmo:n_length_str!=''">
                      <fo:inline xsl:use-attribute-sets="h2">
                        (<xsl:value-of select="tmo:n_length_str"/>)
                      </fo:inline>
                    </xsl:if>
                    <xsl:if test="tmo:n_room!='1'">
                      <fo:inline font-weight="bold" font-size="8pt" color="#575A5D">
                        (<xsl:value-of select="$messages/Room/tmsg[@lang=$lang]"/>&#160;<xsl:value-of select="tmo:n_room"/>)
                      </fo:inline>
                    </xsl:if>
                  </fo:block>
                  <xsl:if test="tmo:n_scheme!=''">
                    <fo:block font-size="8pt" line-height="80%" font-weight="bold" linefeed-treatment="preserve">
                      <fo:inline>
                        <xsl:value-of select="tmo:n_scheme"/>
                      </fo:inline>
                    </fo:block>
                  </xsl:if>
                 </fo:list-item-body>
              </fo:list-item>
            </fo:list-block>
          </fo:block>
        </fo:table-cell>
      </xsl:if>

      <!-- add specific cells for JNode and FNode -->
      <xsl:if test="@typ='JNode' or @typ='FNode'">
        <xsl:variable name="level" select="count(ancestor::tmo:node)-1"/>

        <fo:table-cell xsl:use-attribute-sets="td" display-align="before">
          <fo:block color="#575A5D" font-weight="bold" font-size="9pt" padding-top="1pt">
            <xsl:value-of select="substring(tmo:n_time_str,1,5)"/>
          </fo:block>
        </fo:table-cell>

        <fo:table-cell xsl:use-attribute-sets="td" display-align="before">
          <fo:block>
            <fo:list-block provisional-distance-between-starts="7pt" end-indent="7pt">
              <xsl:attribute name="start-indent"><xsl:value-of select="$level * 5"/>pt</xsl:attribute>
              <fo:list-item>
                <xsl:if test="@typ='FNode'">
                  <xsl:attribute name="padding-top">0.5pt</xsl:attribute>
                  <xsl:attribute name="font-weight">bold</xsl:attribute>
                  <xsl:attribute name="font-size">10</xsl:attribute>
                </xsl:if>
                <fo:list-item-label>
                  <fo:block>
                    <fo:inline font-weight="normal" font-family="FreeMono">&#x2022;</fo:inline>
                  </fo:block>
                </fo:list-item-label>
                <fo:list-item-body start-indent="body-start()">
                  <fo:block>
                    <fo:inline>
                      <xsl:value-of select="tmo:n_title"/>
                    </fo:inline>
                    <xsl:if test="tmo:n_length_str!=''">
                      <fo:inline font-size="9pt">
                        (<xsl:value-of select="tmo:n_length_str"/>)
                      </fo:inline>
                    </xsl:if>
                    <xsl:if test="tmo:n_room!='1'">
                      <fo:inline font-weight="bold" font-size="8pt" color="#575A5D">
                        (<xsl:value-of select="$messages/Room/tmsg[@lang=$lang]"/>&#160;<xsl:value-of select="tmo:n_room"/>)
                      </fo:inline>
                    </xsl:if>
                  </fo:block>
                  <xsl:if test="tmo:n_scheme!=''">
                    <fo:block font-size="8pt" line-height="80%" linefeed-treatment="preserve">
                      <fo:inline>
                        <xsl:value-of select="tmo:n_scheme"/>
                      </fo:inline>
                    </fo:block>
                  </xsl:if>
                 </fo:list-item-body>
              </fo:list-item>
            </fo:list-block>
          </fo:block>
        </fo:table-cell>
      </xsl:if>

      <!-- add common cell each node -->
      <fo:table-cell xsl:use-attribute-sets="td">
        <fo:block-container>
          <fo:block line-height="90%">
            <!-- add study, if there is one -->
            <xsl:if test="tmo:n_study!='0'">
              <fo:inline color="#7E0024" font-size="7pt" font-weight="bold" padding="0.7pt" padding-bottom="0pt" border="1pt solid #7E0024" vertical-align="middle">
                <xsl:value-of select="$messages/StudyShort/tmsg[@lang=$lang]"/><xsl:value-of select="tmo:n_study"/></fo:inline>
                <fo:inline>&#160;</fo:inline>
            </xsl:if>
            <!-- detect name; if empty fill it with the name of the chairman -->
            <fo:inline>
              <xsl:value-of select="tmo:n_name_trimmed"/>
            </fo:inline>
            <xsl:if test="tmo:n_assistants_trimmed!=''">
              <fo:inline>&#47;<xsl:value-of select="tmo:n_assistants_trimmed"/>
              </fo:inline>
            </xsl:if>
          </fo:block>
        </fo:block-container>
      </fo:table-cell>

    </fo:table-row>

    <!-- an empty row as empty space distance -->
    <xsl:if test="@typ='MNode'">
      <fo:table-row>
        <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="3" padding="2pt">
          <fo:block></fo:block>
        </fo:table-cell>
      </fo:table-row>
    </xsl:if>

    <!-- apply this template recursive -->
    <xsl:apply-templates select="tmo:node"/>
  </xsl:template>

</xsl:stylesheet>
